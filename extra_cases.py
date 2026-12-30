"""Post-protocol stress test: genuine vector overpaint, spurious mark and broken band; PDFium independent renderer."""

import json
import tempfile
from fractions import Fraction as F
from pathlib import Path

import fitz
import pypdfium2 as pdfium

from interval_witness import audit, flatten, readcap, readink


def pdfium_check(root):
    path = root / "examples/transfer"
    rows = json.loads((path / "contract.json").read_text())["rows"]
    base = json.loads((path / "audit.json").read_text())
    identical = 0
    per = []
    with pdfium.PdfDocument(str(path / "charts.pdf")) as doc:
        for i, row in enumerate(rows):
            p = doc[i]
            try:
                txt = p.get_textpage()
                c = readcap(txt.get_text_range().replace("\r\n", "\n"))
                txt.close()
                img = p.render(scale=2, grayscale=True)
                v = readink(img.to_pil().convert("L"), row)
                img.close()
                ok = (c[0], flatten(c[1]), v[0], flatten(v[1])) == (
                    base[i]["caption_status"],
                    base[i]["caption"],
                    base[i]["ink_status"],
                    base[i]["ink"],
                )
                identical += ok
                if not ok:
                    per.append(dict(page=i + 1, caption=c[0], ink=v[0]))
            finally:
                p.close()
    return {"identical": identical, "n": len(rows), "differences": per}


def edits(root, temp):
    source = root / "examples/transfer"
    row = json.loads((source / "contract.json").read_text())["rows"][0]
    man = {"format": "interval-witness-v1", "rows": [row]}
    result = {}
    x0, x1, y, v0, v1, n = row["axis"]
    r = row["radius"]
    lo, hi = map(F, row["expected"].strip("[]()").split(","))

    def xp(v):
        return x0 + (x1 - x0) * float((v - F(v0)) / (F(v1) - F(v0)))

    a, b = sorted([xp(lo), xp(hi)])
    mid = (a + b) / 2
    gap = (x1 - x0) / (n - 1)
    for variant in (
        "erase_centerline",
        "overextend_line",
        "third_hollow_marker",
        "undecidable_fill",
        "harmless_margin_note",
    ):
        out = temp / (variant + ".pdf")
        with fitz.open(source / "charts.pdf") as orig, fitz.open() as dst:
            dst.insert_pdf(orig, from_page=0, to_page=0)
            p = dst[0]
            if variant == "erase_centerline":
                p.draw_rect(
                    fitz.Rect(mid - 6, y - 3, mid + 6, y + 3),
                    color=None,
                    fill=(1, 1, 1),
                    overlay=True,
                )
            if variant == "overextend_line":
                p.draw_line(
                    fitz.Point(b + r + 1, y),
                    fitz.Point(b + gap * 0.85, y),
                    color=(0, 0, 0),
                    width=2,
                )
            if variant == "third_hollow_marker":
                p.draw_circle(
                    fitz.Point(x0, y), r, color=(0.1,) * 3, fill=(1, 1, 1), width=1.35
                )
            if variant == "undecidable_fill":
                # Half white, half black disk, wholly within the original dot's outline.
                p.draw_rect(
                    fitz.Rect(a - r * 0.47, y - r * 0.44, a, y + r * 0.44),
                    color=None,
                    fill=(1, 1, 1),
                )
                p.draw_rect(
                    fitz.Rect(a, y - r * 0.44, a + r * 0.47, y + r * 0.44),
                    color=None,
                    fill=(0, 0, 0),
                )
            if variant == "harmless_margin_note":
                p.insert_text(fitz.Point(21, 59), "Calibration: QA copy", fontsize=6)
            dst.save(out)
        rr = audit(out, man)[0]
        result[variant] = {"decision": rr["decision"], "reason": rr["ink_status"]}
    assert all(
        v["decision"] == ("RELEASE" if k == "harmless_margin_note" else "INSPECT")
        for k, v in result.items()
    ), result
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="iw-edges-") as temp:
        result = {
            "real_vector_edits": edits(here, Path(temp)),
            "pdfium": pdfium_check(here),
        }
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        args.out.write_text(text)
    print(text, end="")
