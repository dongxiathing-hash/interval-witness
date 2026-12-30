"""Two-channel audit of a calibrated, template-bound PDF number line. CLI: see README."""

import argparse
import json
import math
import re
import subprocess
import tempfile
from fractions import Fraction as F
from pathlib import Path

from PIL import Image

ACTIONS = ["RELEASE", "REDRAW", "RECAPTION", "REPAIR_BOTH", "RESTORE_TEXT", "INSPECT"]


def rat(s):
    s = str(s).strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:/\d+|\.\d+)?|\.\d+)", s):
        raise ValueError("non-rational token")
    return F(s)


def parse(s):
    s = s.strip()
    if len(s) < 5 or s[0] not in "[(" or s[-1] not in "])":
        raise ValueError("invalid delimiters")
    a, b = map(rat, s[1:-1].split(","))
    if a >= b:
        raise ValueError("endpoints must increase")
    return a, b, s[0] == "[", s[-1] == "]"


def ser(z):
    a, b, l, r = z
    return ("[" if l else "(") + str(a) + "," + str(b) + ("]" if r else ")")


def inside(z, x):
    a, b, l, r = z
    return (a < x or (l and a == x)) and (x < b or (r and x == b))


def witness(z, w):
    edges = sorted(set(z[:2] + w[:2]))
    for x in edges + [(a + b) / 2 for a, b in zip(edges, edges[1:])]:
        p, q = inside(z, x), inside(w, x)
        if p != q:
            return {"x": str(x), "source_contains": p, "observed_contains": q}
    if z != w:
        raise ArithmeticError("interval witness missing")
    return None


def readcap(txt):
    found = re.findall(r"^[ \t]*Band:[ \t]*([^\n\r]*)$", txt, flags=re.M)
    if not found:
        return "missing", None
    if len(found) != 1:
        return "ambiguous", None
    try:
        return "ok", parse(found[0])
    except (ValueError, ZeroDivisionError):
        return "ambiguous", None


def readink(im, row):
    W, H = im.size
    w, h = row["width"], row["height"]
    if abs(W - 2 * w) > 1 or abs(H - 2 * h) > 1:
        return "page dimensions mismatch", None
    sx, sy = W / w, H / h
    x0, x1, y, start, end, n = row["axis"]
    r = row["radius"]
    a, b = rat(start), rat(end)
    if not (isinstance(n, int) and 3 <= n <= 100 and x1 > x0 and a != b and r > 2):
        return "invalid axis", None
    pix = im.load()
    marks = []
    angles = [
        math.radians(t)
        for t in (
            30,
            45,
            60,
            75,
            90,
            105,
            120,
            135,
            150,
            210,
            225,
            240,
            255,
            270,
            285,
            300,
            315,
            330,
        )
    ]
    for k in range(n):
        x = x0 + (x1 - x0) * k / (n - 1)

        def tone(u, v):
            xx = math.floor((x + u * r) * sx)
            yy = math.floor((y + v * r) * sy)
            if not (0 <= xx < W and 0 <= yy < H):
                raise ValueError("axis outside page")
            return pix[xx, yy]

        try:
            ink = sum(
                min(
                    tone(t * math.cos(ang), t * math.sin(ang))
                    for t in (0.88, 0.94, 1, 1.06, 1.12)
                )
                < 125
                for ang in angles
            )
        except ValueError:
            return "axis outside page", None
        if ink <= 2:
            continue
        if ink < 16:
            return "uncertain perimeter", None
        samples = [
            tone(i * 0.1, j * 0.1)
            for i in range(-4, 5)
            for j in range(-4, 5)
            if i * i + j * j <= 16
        ]
        fill = sum(c < 125 for c in samples) / len(samples)
        if fill <= 0.12:
            closed = False
        elif fill >= 0.83:
            closed = True
        else:
            return "uncertain marker fill", None
        marks.append((a + (b - a) * k / (n - 1), closed))
    if len(marks) != 2:
        return "expected two endpoint rings; observed " + str(len(marks)), None

    # A pair of rings alone is not a band. Check the visible bar along its calibrated axis.
    def drawpos(v):
        return x0 + (x1 - x0) * float((v - a) / (b - a))

    lo, hi = sorted(drawpos(v) for v, filled in marks)
    run = 0
    for xx in range(math.ceil(x0 * sx), math.floor(x1 * sx)):
        u = (xx + 0.5) / sx
        if min(abs(u - lo), abs(u - hi)) < r + 2:
            run = 0
            continue
        inside_bar = lo < u < hi
        dark = min(pix[xx, math.floor((y + dy) * sy)] for dy in (-0.3, 0, 0.3)) < 125
        run = 0 if dark == inside_bar else run + 1
        if run >= max(4, round(2 * sx)):
            return "band stroke missing or outside endpoints", None
    (a, l), (b, r) = sorted(marks)
    return "ok", (a, b, l, r)


def flatten(z):
    return ser(z) if z is not None else None


def decide(src, ink, cap):
    ir, iy = ink
    cr, cy = cap
    if ir != "ok" or cr == "ambiguous":
        return "INSPECT"
    if cr == "missing":
        return "RESTORE_TEXT" if iy == src else "REPAIR_BOTH"
    return {
        (True, True): "RELEASE",
        (True, False): "RECAPTION",
        (False, True): "REDRAW",
        (False, False): "REPAIR_BOTH",
    }[iy == src, cy == src]


def audit(pdf, manifest, cross=True):
    import fitz

    rows = manifest["rows"]
    if manifest.get("format") != "interval-witness-v1" or [
        r["page"] for r in rows
    ] != list(range(1, len(rows) + 1)):
        raise ValueError("invalid layout manifest")
    pdf = str(Path(pdf).resolve())
    txt = (
        subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", pdf, "-"],
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .split("\f")
    )
    if txt and not txt[-1].strip():
        txt.pop()
    z = []
    with tempfile.TemporaryDirectory(prefix="iw-") as scratch, fitz.open(pdf) as doc:
        if len(txt) != len(rows) or len(doc) != len(rows):
            raise ValueError("PDF page count does not match manifest")
        subprocess.run(
            ["pdftoppm", "-r", "144", "-gray", pdf, scratch + "/ink"],
            check=True,
            capture_output=True,
        )
        raster = sorted(
            Path(scratch).glob("ink-*.pgm"), key=lambda p: int(p.stem.split("-")[-1])
        )
        if len(raster) != len(rows):
            raise ValueError("PDF raster count mismatch")
        for row, tt, img, pg in zip(rows, txt, raster, doc):
            src = parse(row["expected"])
            cp = readcap(tt)
            with Image.open(img) as im:
                ink = readink(im, row)
            cp2, ink2 = cp, ink
            if cross:
                cp2 = readcap(pg.get_text("text"))
                pix = pg.get_pixmap(
                    matrix=fitz.Matrix(2, 2), colorspace=fitz.csGRAY, alpha=False
                )
                ink2 = readink(
                    Image.frombytes("L", (pix.width, pix.height), pix.samples), row
                )
            act = decide(src, ink, cp)
            if cp != cp2 or ink != ink2:
                act = "INSPECT"
            z.append(
                dict(
                    page=row["page"],
                    expected=ser(src),
                    ink=flatten(ink[1]),
                    ink_status=ink[0],
                    caption=flatten(cp[1]),
                    caption_status=cp[0],
                    engines_agree=cp == cp2 and ink == ink2,
                    decision=act,
                    ink_witness=witness(src, ink[1]) if ink[1] is not None else None,
                    caption_witness=witness(src, cp[1]) if cp[1] is not None else None,
                )
            )
    return z


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf")
    p.add_argument("manifest")
    p.add_argument("--out")
    a = p.parse_args()
    results = audit(a.pdf, json.loads(Path(a.manifest).read_text()))
    s = json.dumps(results, indent=2) + "\n"
    if a.out:
        Path(a.out).write_text(s)
    else:
        print(s, end="")
