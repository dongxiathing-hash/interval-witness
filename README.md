# Interval Witness

**A chart and its caption can agree and still give the wrong answer.** On [page 8 of the transfer PDF](examples/transfer/charts.pdf#page=8) the author permits −1.5, but both printed ink and selectable text exclude it. Interval Witness returns that exact counterexample, recommends repairing **both** channels, and retrieves the corresponding repair rule from a read-only Knolo Knowledge Image.

[Offline evidence reader](demo.html) · [PDF](examples/transfer/charts.pdf) · [six original repair rules](skills) · [full measurements](evidence/metrics.json) · [verified receipts](evidence/receipts)

![Actual page 8: an open left ring at minus 1.5 agrees with the wrong caption.](evidence/case-08.png)

*The trusted source is* `[-3/2,3/2)`*. Both export channels instead say* `(-3/2,3/2)`*. Test the number* `-3/2`*.*

## Verify in under a minute

With a recent Node.js (tested v24), install the locked packages. After installation, all verification and generation below work offline. No keys or hosted registry account are needed.

```sh
npm ci --ignore-scripts --no-audit --no-fund
export PATH="$PWD/node_modules/.bin:$PATH"
knolo receipt verify evidence/receipts/twinslip.bundle.json --pack pack/skills.v5
knolo receipt cite   evidence/receipts/twinslip.bundle.json --pack pack/skills.v5
python3 replay_knolo.py                 # fresh mount, search/get all six rules; unrelated query abstains
```

Image SHA-256 **`a315b363e1390e4f7f66f85202130e7152f477baaee0b97c721f2f3475d49d0f`**  
State root **`sha256-0ced00e3355fbc5b85af2989455b53405f2f5f156f3c8231dead421920556c0c`**

[Actual verify JSON](evidence/receipts/twinslip.verify.json) returns `ok: true`, identity `box:reader`, `redactedCaller: true`. [Actual cite JSON](evidence/receipts/twinslip.cite.json) returns the same byte and state pins and bundle `sha256-b2dc1afd71ce4b58ae72ea01ef312e707a3d3d7aa011f1cd249fd691ccfe885f`. **A receipt authenticates retrieval from the pinned rules. It does not prove a chart reading.** Pixel observations and exact rational witnesses are separately reproducible.

## Audit a PDF, not just a saved demonstration

Install Poppler utilities (`pdftotext`, `pdftoppm`) and Ghostscript (`gs`, extra lifecycle tests only) through your operating system. Use Python 3.12 in a virtual environment:

```sh
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements.txt
python report.py examples/transfer/charts.pdf examples/transfer/contract.json --out report.json
python evaluate.py                       # compare actual binary gates and exact actions
python extra_cases.py                    # independent PDFium; physically altered vector charts
python check_svg.py                      # optional: Inkscape exports a separately authored SVG
python build_pack.py --out rebuilt-pack   # fresh publisher, no user directories indexed
```

The source contract is a [small JSON manifest](examples/transfer/contract.json), **one per page**. Coordinates are PDF points from the top left: `axis=[left_x,right_x,y,value_left,value_right,tick_count]`; width, height and outline radius are also in points. The expected mathematical interval is supplied by the author, not inferred from either export. Reversed axes and rational ticks work. The reader finds two endpoint rings on this lattice without seeing the expected endpoints, classifies their fills, checks the band stroke, and parses the canonical selectable `Band:` line. Poppler and MuPDF must agree. The report separately compares each recovered set with the source. For unequal bounded intervals it tries endpoints, then one rational midpoint between each consecutive pair: membership is constant within each intervening open cell, so a difference cannot be missed for supported intervals.

No developer setup? Download this repository and open **demo.html** as a local file. The previews show actual rendered fixture pages, not reconstructions of the claimed answer. The reader makes no network requests.

## What worked and what didn't

The [protocol](PROTOCOL.md) separated a **30-page ReportLab development set** from a **144-page Matplotlib transfer set** with new layouts, values, reversed axes, and open/closed ends. Each of the 12 transfer families has 12 samples. These are controlled synthetic fixtures from a shared semantic specification, not field estimates; there is no claim of general PDF OCR accuracy.

| Release gate on 144 transfer pages | Correct release/hold | Unsafe releases | Unnecessary holds |
|---|---:|---:|---:|
| Trusted source + both recovered channels | 144 | 0 | 0 |
| Compare ink with caption (no source) | 132 | 12 | 0 |
| Compare selectable caption with source | 108 | 36 | 0 |
| Compare printed ink with source | 96 | 48 | 0 |
| Always hold | 108 | 0 | 36 |

All **144/144 exact repair labels** matched (not only release/hold); the wrong channels generated **96 concrete witnesses**. An independently rendered PDFium pass reproduced all 144 pairs of channel observations. A separate exhaustive test checked 3,600 ordered interval pairs, including all 3,540 unequal pairs, using an independently implemented membership oracle. Actual raster reprint and text-to-outline exports held for caption restoration; blank/wrong-size documents held for inspection. A truly missing page correctly refused the manifest. After the original test we noticed two correct rings alone do not form a line: [additional vector edits](evidence/stress-metrics.json) cover erased and extended strokes, a third mark, and an undecidable fill, while a harmless margin note still passes. All original observations remained unchanged. A [separately authored SVG](examples/svg-transfer/range.svg), exported by Inkscape rather than either fixture writer, illustrates the same failure in a calibration card: both channels incorrectly admit x=1 ([actual report](evidence/inkscape-svg.json)). Six portable receipts and a fresh isolated publisher rebuild were separately verified. All eight cases in the offline reader were clicked at 1280, 390 and 320 pixels wide, with [zero network requests or JavaScript errors](evidence/demo-smoke.json).

**Boundaries:** the input must be one unrotated, finite, nondegenerate, single-band chart per page on a known black-on-white linear lattice. This is not general image or axis-label OCR, a PDF/UA checker, or a safeguard against a wrong contract. It does not recover arbitrary wording, tiny/sub-threshold gaps, arbitrary off-axis marks, continuous nonlinear axes, scale labels that contradict the supplied calibration, or adversarial charts. Review the source export if anything lies outside these assumptions. A release is limited to the reported diagram's range, not the whole document or its use in a high-stakes setting.

## Files and authorship

- `interval_witness.py`, `report.py`: actual dual-channel audit, rational witnesses and receipt-backed reporting on supplied PDF/manifest pairs.
- `fixtures.py`: generate additional original datasets with either writer; e.g. `python fixtures.py fresh --backend matplotlib --count 48 --seed 137`.
- `skills/`, `pack/`, `replay_knolo.py`, `build_pack.py`: all six source rules, a 14,270-byte original image, independent read-only receiver and isolated rebuild. Query text is generic and deliberately public.
- [Recorded transfer observations](examples/transfer/audit.json), [out-of-band labels](examples/transfer/truth.json), [sample end-to-end report](evidence/sample-report.json), [test plan](PROTOCOL.md). The auditor never opens the labels; they are used only for scoring.

**Disclosure:** an OpenAI Dot agent using GPT-6.2 Astra Max authored and tested the original code, rule text, data-generating fixtures, and demo for this project. No human-authorship claim is made. First-party contribution: [Apache-2.0](LICENSE); tooling is installed separately under its own licenses. No third-party PDFs, fonts, private notes, student work or data are bundled. This is an independent work using the [official Knolo project](https://github.com/HiveForensics-AI/knolo-core), not a statement by its maintainers.
