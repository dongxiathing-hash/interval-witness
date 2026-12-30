"""Independently mount the published pack, retrieve and read each repair rule; optionally export receipts."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

CASES = {
    "RELEASE": ("contractmatch", "release independent agreement"),
    "REDRAW": ("markerfix", "redraw plot caption"),
    "RECAPTION": ("captionfix", "repair selectable mathematical caption"),
    "REPAIR_BOTH": ("twinslip", "rebuild both mathematical channels"),
    "RESTORE_TEXT": ("lostlayer", "restore absent text layer"),
    "INSPECT": ("inkunread", "stop channel ambiguous"),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run(here, B, out=None):
    exe = lambda s: str(B / s) if B else s
    call = lambda s, args: subprocess.run(
        [exe(s), *map(str, args)], capture_output=True, check=True, text=True
    ).stdout
    img = here / "pack/skills.v5"
    policy = here / "pack/policy.json"
    pin = json.loads((here / "pack/pins.json").read_text())["scopes"]["skills"][
        "sha256"
    ]
    assert sha(img) == pin
    now = json.loads((here / "examples/transfer/audit.json").read_text())
    with tempfile.TemporaryDirectory(prefix="iw-knolo-") as d:
        d = Path(d)
        cfg = d / "receiver.json"
        audit = d / "audit"
        call(
            "knolo",
            [
                "mount",
                "add",
                "sha256:" + pin,
                "--path",
                img,
                "--policy",
                policy,
                "--config",
                cfg,
                "--id",
                "skills",
                "--agent",
                "interval-reader",
                "--audit-dir",
                audit,
            ],
        )
        p = subprocess.Popen(
            [exe("knolo-mcp"), "--config", str(cfg)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )

        def rpc(i, method, params):
            msg = {"jsonrpc": "2.0", "method": method, "params": params}
            if i:
                msg["id"] = i
            p.stdin.write(json.dumps(msg) + "\n")
            p.stdin.flush()
            if i:
                resp = json.loads(p.stdout.readline())
                assert resp.get("id") == i and "result" in resp, resp
                return resp["result"]

        def tool(i, n, arg):
            v = rpc(i, "tools/call", {"name": n, "arguments": arg})
            assert not v.get("isError"), v
            return v["structuredContent"]

        try:
            rpc(
                1,
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "interval-witness-receiver",
                        "version": "1.0",
                    },
                },
            )
            rpc(None, "notifications/initialized", {})
            outcomes = {}
            tools = [x["name"] for x in rpc(2, "tools/list", {})["tools"]]
            assert sorted(tools) == sorted(
                ["knolo_get", "knolo_search", "knolo_verify", "knolo_status"]
            )
            root = tool(3, "knolo_verify", {"imageId": "skills"})
            assert "true" in json.dumps(root).lower()
            for j, (dec, (slug, query)) in enumerate(CASES.items()):
                base = 10 + 5 * j
                example = next(t for t in now if t["decision"] == dec)
                ans = tool(
                    base,
                    "knolo_search",
                    {"query": query, "imageIds": ["skills"], "limit": 1},
                )
                if "hits" not in ans:
                    raise RuntimeError("Unexpected search result: " + str(ans)[:1800])
                hit = ans["hits"][0]
                read = tool(
                    base + 1,
                    "knolo_get",
                    {
                        "imageId": "skills",
                        "stateRoot": hit["stateRoot"],
                        "objectId": hit["objectId"],
                    },
                )
                assert slug in json.dumps(read), (query, slug, read)
                raw = next(
                    json.loads(t.read_text())
                    for t in audit.glob("*.json")
                    if json.loads(t.read_text()).get("query") == query
                )
                assert raw["queryResult"]["hits"][0]["objectId"] == hit["objectId"]
                receipt = raw["receiptId"]
                bundle = d / (slug + ".bundle.json")
                call(
                    "knolo",
                    [
                        "receipt",
                        "export",
                        receipt,
                        "--config",
                        cfg,
                        "--out",
                        bundle,
                        "--redact",
                    ],
                )
                verified = json.loads(
                    call("knolo", ["receipt", "verify", bundle, "--pack", img])
                )
                citation = json.loads(
                    call("knolo", ["receipt", "cite", bundle, "--pack", img])
                )
                if (
                    verified.get("ok") is not True
                    or verified.get("receiptId") != receipt
                    or verified.get("byteSha256") != pin
                    or not verified.get("redactedCaller")
                ):
                    raise ValueError("failed bundle verification")
                if citation.get("version") != "knolo-verified-answer-v1":
                    raise ValueError("unexpected citation")
                result = {
                    "page": example["page"],
                    "decision": dec,
                    "query": query,
                    "rule": slug,
                    "object_id": hit["objectId"],
                    "receipt_id": receipt,
                    "bundle_name": bundle.name,
                    "ink_witness": example["ink_witness"],
                    "caption_witness": example["caption_witness"],
                }
                if out:
                    out.mkdir(parents=True, exist_ok=True)
                    (out / bundle.name).write_bytes(bundle.read_bytes())
                    (out / (slug + ".cite.json")).write_text(
                        json.dumps(citation, indent=2) + "\n"
                    )
                    (out / (slug + ".verify.json")).write_text(
                        json.dumps(verified, indent=2) + "\n"
                    )
                outcomes[dec] = result
            # No rule retrieval is manufactured for an unrelated request.
            no = tool(
                55,
                "knolo_search",
                {"query": "horticulture", "imageIds": ["skills"], "limit": 1},
            )
            assert not no["hits"], no
            if out:
                (out / "index.json").write_text(
                    json.dumps(
                        {
                            "pin": pin,
                            "results": outcomes,
                            "unrelated_query_hit_count": 0,
                        },
                        indent=2,
                    )
                    + "\n"
                )
            return {k: v["query"] for k, v in outcomes.items()}
        finally:
            p.stdin.close()
            p.wait(timeout=20)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", type=Path, help="npm bin directory; defaults to PATH")
    ap.add_argument("--make-receipts", type=Path)
    args = ap.parse_args()
    print(
        json.dumps(
            run(Path(__file__).resolve().parent, args.bin, args.make_receipts), indent=2
        )
    )
