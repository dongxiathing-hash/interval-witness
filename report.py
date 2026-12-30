"""One-step receiver: audit a PDF and cite one verified, offline Knolo repair per outcome."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from interval_witness import audit
from replay_knolo import CASES


def report(root, pdf, contract, exe):
    rows = audit(pdf, json.loads(contract.read_text()))
    refs = {}
    pin = json.loads((root / "pack/pins.json").read_text())["scopes"]["skills"][
        "sha256"
    ]
    binding = json.loads((root / "evidence/receipts/index.json").read_text())
    if binding["pin"] != pin:
        raise ValueError("rule index differs from shipped image")
    for action in sorted({r["decision"] for r in rows}):
        rule, query = CASES[action]
        src = root / "evidence/receipts" / (rule + ".bundle.json")
        img = root / "pack/skills.v5"

        def k(cmd):
            return json.loads(
                subprocess.run(
                    [exe, "receipt", cmd, str(src), "--pack", str(img)],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout
            )

        v = k("verify")
        c = k("cite")
        raw = json.loads(src.read_text())
        hit = binding["results"][action]
        if not (
            v.get("ok") is True
            and v["receiptId"] == hit["receipt_id"]
            and v["redactedCaller"]
            and c["pack"]["byteSha256"] == pin
            and c["bundleSha256"]
            == "sha256-" + hashlib.sha256(src.read_bytes()).hexdigest()
            and raw["receipt"]["query"] == query
            and hit["object_id"] == raw["receipt"]["queryResult"]["hits"][0]["objectId"]
        ):
            raise ValueError("receipt did not verify for " + action)
        refs[action] = {
            "rule": rule,
            "query": query,
            "object_id": hit["object_id"],
            "citation": c,
        }
    return {
        "format": "interval-witness-report-v1",
        "rule_receipts": refs,
        "audit": rows,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("contract", type=Path)
    p.add_argument("--knolo", default="knolo")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    res = report(Path(__file__).resolve().parent, a.pdf, a.contract, a.knolo)
    s = json.dumps(res, indent=2) + "\n"
    if a.out:
        a.out.write_text(s)
    else:
        print(s, end="")
