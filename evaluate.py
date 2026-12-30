"""Test semantic witnesses, binary baselines, style transfer, and PDF lifecycle failures."""

import argparse
import json
import os
import subprocess
import tempfile
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

import fitz

from interval_witness import audit, parse, witness


def baselines(result, truth):
    assert len(result) == len(truth) and [r["page"] for r in result] == [
        r["page"] for r in truth
    ]
    out = {}
    for name, fun in {
        "text_only": lambda x: x["caption"] == x["expected"],
        "ink_only": lambda x: x["ink"] == x["expected"],
        "ink_caption_agreement": lambda x: x["ink"] is not None
        and x["ink"] == x["caption"],
        "always_hold": lambda x: False,
        "dual_source_audit": lambda x: x["decision"] == "RELEASE",
    }.items():
        corr = fa = fh = 0
        for r, t in zip(result, truth):
            isclean = t["decision"] == "RELEASE"
            decision = fun(r)
            corr += isclean == decision
            fa += decision and not isclean
            fh += isclean and not decision
        out[name] = {
            "correct": corr,
            "n": len(result),
            "false_releases": fa,
            "false_holds": fh,
            "accuracy": round(corr / len(result), 5),
        }
    out["exact_action"] = {
        "correct": sum(r["decision"] == t["decision"] for r, t in zip(result, truth)),
        "n": len(result),
        "renderers_agree": sum(r["engines_agree"] for r in result),
        "concrete_channel_witnesses": sum(
            int(bool(r["ink_witness"])) + int(bool(r["caption_witness"]))
            for r in result
        ),
    }
    return out


def brute():
    vals = list(map(F, ["-3", "-1", "0", "1/2", "1", "3"]))
    intervals = [
        (a, b, l, r)
        for a, b in combinations(vals, 2)
        for l, r in product([False, True], repeat=2)
    ]

    def explicit(s, x):
        a, b, l, r = s
        if x == a:
            return bool(l)
        if x == b:
            return bool(r)
        return a < x < b

    grid = [F(i, 4) for i in range(-13, 14)]
    different = 0
    for a, b in product(intervals, repeat=2):
        yes = any(explicit(a, x) != explicit(b, x) for x in grid)
        w = witness(a, b)
        assert bool(w) == yes
        if w:
            x = F(w["x"])
            p, q = explicit(a, x), explicit(b, x)
            assert p != q and p == w["source_contains"] and q == w["observed_contains"]
            different += 1
    assert parse("(.500, 2]") == parse("(1/2,2.000]") and parse(
        "[+0.125, 3/2)"
    ) == parse("[1/8,1.5)")
    return dict(
        ordered_pairs=len(intervals) ** 2,
        different_with_verified_witness=different,
        canonical_notations=2,
    )


def stress(src, contract):
    import copy

    with tempfile.TemporaryDirectory(prefix="iw-stress-") as d:
        d = Path(d)
        man = {"format": contract["format"], "rows": [contract["rows"][0]]}
        solo = d / "original.pdf"
        with fitz.open(src) as A, fitz.open() as B:
            B.insert_pdf(A, from_page=0, to_page=0)
            B.save(solo)
        with fitz.open(solo) as D:
            p = D[0]
            rect = p.rect
            pix = p.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        with fitz.open() as B:
            p = B.new_page(width=rect.width, height=rect.height)
            p.insert_image(rect, stream=pix.tobytes("png"))
            B.save(d / "raster.pdf")
        subprocess.run(
            [
                "gs",
                "-dSAFER",
                "-dNOPAUSE",
                "-dBATCH",
                "-sDEVICE=pdfwrite",
                "-dNoOutputFonts",
                "-sOutputFile=" + str(d / "outline.pdf"),
                str(solo),
            ],
            check=True,
            capture_output=True,
        )
        tests = {
            "saved_single_page": audit(solo, man)[0]["decision"],
            "raster_reprint": audit(d / "raster.pdf", man)[0]["decision"],
            "outlined_caption": audit(d / "outline.pdf", man)[0]["decision"],
        }
        wrong = copy.deepcopy(man)
        wrong["rows"][0]["width"] += 18
        tests["wrong_page_geometry"] = audit(solo, wrong)[0]["decision"]
        with fitz.open() as B:
            B.new_page(width=rect.width, height=rect.height)
            B.save(d / "blank.pdf")
        tests["both_unreadable"] = audit(d / "blank.pdf", man)[0]["decision"]
        try:
            audit(solo, contract)
        except ValueError as e:
            tests["missing_pages"] = str(e)
        assert tests == {
            "saved_single_page": "RELEASE",
            "raster_reprint": "RESTORE_TEXT",
            "outlined_caption": "RESTORE_TEXT",
            "wrong_page_geometry": "INSPECT",
            "both_unreadable": "INSPECT",
            "missing_pages": "PDF page count does not match manifest",
        }, tests
        return tests


def go(here):
    summary = {}
    for key in ("dev", "transfer"):
        path = here / "examples" / key
        man = json.loads((path / "contract.json").read_text())
        truth = json.loads((path / "truth.json").read_text())
        # Relocate a reader to an empty working directory; compare full page observations.
        prior = json.loads((path / "audit.json").read_text())
        home = Path.cwd()
        with tempfile.TemporaryDirectory(prefix="iw-replay-") as temp:
            try:
                os.chdir(temp)
                replay = audit(path / "charts.pdf", man)
            finally:
                os.chdir(home)
        assert replay == prior
        summary[key] = baselines(replay, truth)
        assert summary[key]["exact_action"]["correct"] == len(truth)
        if key == "transfer":
            nums = summary[key]
            assert all(
                nums["dual_source_audit"]["accuracy"] - nums[n]["accuracy"] >= 0.1
                for n in ("ink_only", "text_only")
            )
            summary["pdf_lifecycle"] = stress(path / "charts.pdf", man)
    summary["rational_witness"] = brute()
    summary["replays"] = (
        "identical full observations from a clean working directory; both corpora"
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out")
    a = p.parse_args()
    result = go(Path(__file__).resolve().parent)
    s = json.dumps(result, indent=2) + "\n"
    if a.out:
        Path(a.out).write_text(s)
    print(s, end="")
