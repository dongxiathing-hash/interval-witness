"""An original, separately authored vector diagram exported by Inkscape, NOT fixtures.py.
Only the original SVG and observations are shipped; platform fonts and generated PDF are not redistributed.
"""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from interval_witness import audit


def run(root):
    folder = root / "examples/svg-transfer"
    with tempfile.TemporaryDirectory(prefix="iw-svg-") as wd:
        pdf = Path(wd) / "range.pdf"
        subprocess.run(
            [
                "inkscape",
                str(folder / "range.svg"),
                "--export-type=pdf",
                "--export-filename=" + str(pdf),
            ],
            capture_output=True,
            check=True,
        )
        value = audit(pdf, json.loads((folder / "contract.json").read_text()))[0]
        assert (
            value["decision"] == "REPAIR_BOTH"
            and value["engines_agree"]
            and value["ink_witness"]
            == value["caption_witness"]
            == {"x": "1", "source_contains": False, "observed_contains": True}
        ), value
        return value


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    val = json.dumps(run(Path(__file__).resolve().parent), indent=2) + "\n"
    if a.out:
        a.out.write_text(val)
    print(val, end="")
