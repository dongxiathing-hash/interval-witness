"""Generate our own chart contracts and publisher fixtures. No external data.
Coordinates are points from TOP LEFT throughout. The generator never imports the auditor.
"""

import json
import random
from fractions import Fraction as F
from pathlib import Path

MODES = [
    "clean",
    "cosmetic",
    "reverse",
    "inkClosure",
    "inkCoordinate",
    "captionClosure",
    "captionValue",
    "sameWrong",
    "divergentWrong",
    "lostDot",
    "duplicateCaption",
    "noCaption",
]


def val(n):
    f = F(n)
    return str(f.numerator) if f.denominator == 1 else ("%g" % float(f))


def fmt(k):
    a, b, lc, rc = k
    return ("[" if lc else "(") + val(a) + ", " + val(b) + ("]" if rc else ")")


def dataset(out, backend, n, seed):
    rng = random.Random(seed)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    import os

    os.environ.setdefault("SOURCE_DATE_EPOCH", "1700000000")
    rows = []
    truth = []
    arts = []
    for i in range(n):
        mode = MODES[i % len(MODES)]
        # A reader can request a fresh corpus with a different seed.
        w, h = rng.choice([(312, 175), (328, 184), (360, 200), (390, 194)])
        x0 = rng.randint(27, 39)
        x1 = w - rng.randint(28, 42)
        y = rng.randint(81, 106)
        tickN = rng.randint(7, 10)
        r = rng.choice([4.5, 5.1, 5.5, 6.0])
        off = F(rng.randint(-13, -4), rng.choice([1, 2]))
        step = F(rng.choice([1, 2, 3]), rng.choice([1, 2]))
        v0 = off
        v1 = off + step * (tickN - 1)
        rev = mode == "reverse" or rng.random() < 0.28
        if rev:
            v0, v1 = v1, v0
        t1 = rng.randint(1, 2)
        t2 = rng.randint(tickN - 3, tickN - 2)
        av, bv = off + step * t1, off + step * t2
        lc = bool(rng.getrandbits(1))
        rc = bool(rng.getrandbits(1))
        truthI = (av, bv, lc, rc)
        ink = list(truthI)
        cap = list(truthI)
        if mode in ("inkClosure", "sameWrong", "divergentWrong"):
            ink[2] = not ink[2]
        if mode == "inkCoordinate":
            ink[1] += step
        if mode in ("captionClosure", "sameWrong"):
            cap[2] = not cap[2]
        if mode in ("captionValue", "divergentWrong"):
            cap[0] -= step
        which = {
            "inkClosure": "REDRAW",
            "inkCoordinate": "REDRAW",
            "captionClosure": "RECAPTION",
            "captionValue": "RECAPTION",
            "sameWrong": "REPAIR_BOTH",
            "divergentWrong": "REPAIR_BOTH",
            "lostDot": "INSPECT",
            "duplicateCaption": "INSPECT",
            "noCaption": "RESTORE_TEXT",
        }.get(mode, "RELEASE")
        rows.append(
            dict(
                page=i + 1,
                width=w,
                height=h,
                axis=[x0, x1, y, str(v0), str(v1), tickN],
                radius=r,
                expected=fmt(truthI),
            )
        )
        truth.append(dict(page=i + 1, mode=mode, decision=which))
        arts.append((rows[-1], mode, ink, cap, rng.randint(0, 2)))
    if backend == "reportlab":
        from reportlab.pdfgen.canvas import Canvas

        c = Canvas(str(out / "charts.pdf"), invariant=1, pageCompression=1)
        for row, mode, ink, cap, style in arts:
            w, h = row["width"], row["height"]
            c.setPageSize((w, h))
            line = lambda a, b, cx, d, weight, shade: (
                c.setStrokeGray(shade),
                c.setLineWidth(weight),
                c.line(a, h - b, cx, h - d),
            )

            def circle(x, y, r, closed):
                c.setStrokeGray(0.1)
                c.setFillGray(0.08 if closed else 1)
                c.setLineWidth(1.35)
                c.circle(x, h - y, r, fill=1, stroke=1)

            def txt(x, y, s, size):
                c.setFillGray(0.15)
                c.setFont("Helvetica", size)
                c.drawString(x, h - y, s)

            paint(row, mode, ink, cap, style, line, circle, txt)
            c.showPage()
        c.save()
    elif backend == "matplotlib":
        os.environ.setdefault("MPLBACKEND", "Agg")
        import matplotlib

        matplotlib.use("Agg")
        matplotlib.rcParams.update({"pdf.fonttype": 42, "pdf.use14corefonts": True})
        from datetime import datetime, timezone

        from matplotlib.backends.backend_pdf import PdfPages
        from matplotlib.figure import Figure
        from matplotlib.patches import Circle

        with PdfPages(
            out / "charts.pdf",
            metadata={
                "Title": "Interval Witness transfer figures",
                "CreationDate": datetime(2026, 1, 1, tzinfo=timezone.utc),
                "Creator": "Interval Witness",
            },
        ) as book:
            for row, mode, ink, cap, style in arts:
                w, h = row["width"], row["height"]
                fig = Figure(figsize=(w / 72, h / 72))
                ax = fig.add_axes([0, 0, 1, 1])
                ax.set(xlim=(0, w), ylim=(h, 0))
                ax.axis("off")

                def line(a, b, c, d, weight, shade):
                    ax.plot(
                        [a, c],
                        [b, d],
                        lw=weight,
                        c=str(shade),
                        solid_capstyle="butt",
                        zorder=1,
                    )

                def circle(x, y, r, closed):
                    ax.add_patch(
                        Circle(
                            (x, y),
                            r,
                            fill=True,
                            edgecolor=".09",
                            facecolor=".07" if closed else "1",
                            lw=1.6,
                            zorder=2,
                        )
                    )

                def txt(x, y, s, size):
                    ax.text(
                        x,
                        y,
                        s,
                        ha="left",
                        va="baseline",
                        fontsize=size,
                        color=".13",
                        family="sans-serif",
                    )

                paint(row, mode, ink, cap, style, line, circle, txt)
                book.savefig(fig)
    else:
        raise ValueError("unsupported backend")
    (out / "contract.json").write_text(
        json.dumps({"format": "interval-witness-v1", "rows": rows}, indent=2) + "\n"
    )
    (out / "truth.json").write_text(json.dumps(truth, indent=2) + "\n")


def paint(row, mode, ink, cap, style, line, circle, txt):
    w, h = row["width"], row["height"]
    x0, x1, y, sv0, sv1, n = row["axis"]
    v0, v1 = F(sv0), F(sv1)
    r = row["radius"]
    pos = lambda v: x0 + (x1 - x0) * float((v - v0) / (v1 - v0))
    txt(x0, 28, "INTERVAL WITNESS", 12)
    txt(x0, 42, "Instrument admissible range / worksheet " + str(row["page"]), 8)
    line(x0, y, x1, y, 0.55, 0.66)
    for j in range(n):
        v = v0 + (v1 - v0) * j / (n - 1)
        x = pos(v)
        line(x, y + 10, x, y + 13, 0.7, 0.56)
        txt(x - 4, y + 23, val(v), 7)
    ax, bx = pos(ink[0]), pos(ink[1])
    line(ax, y, bx, y, 2.3, 0.16)
    if mode != "lostDot":
        circle(ax, y, r, ink[2])
    circle(bx, y, r, ink[3])
    capstr = fmt(cap)
    if mode == "cosmetic":
        capstr = capstr.replace(", ", ",   ")
    if mode != "noCaption":
        txt(x0, h - 20, "Band: " + capstr, 10)
    if mode == "duplicateCaption":
        txt(x0, h - 36, "Band: " + capstr, 10)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("directory")
    p.add_argument("--backend", choices=["reportlab", "matplotlib"], required=True)
    p.add_argument("--count", type=int, default=30)
    p.add_argument("--seed", type=int, default=417)
    a = p.parse_args()
    dataset(a.directory, a.backend, a.count, a.seed)
