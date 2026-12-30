"""Fresh isolated publisher. No home, transcript, memory, other files or credentials are indexed."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def build(root, bin, out):
    paths = sorted((root / "skills").glob("*/SKILL.md"))
    if len(paths) != 6:
        raise ValueError("expected exactly six author rules")
    if out.exists() and any(out.iterdir()):
        raise ValueError("output directory must be new or empty")
    with tempfile.TemporaryDirectory(prefix="iw-build-") as td:
        td = Path(td)
        home = td / "publisher"
        empty = td / "empty"
        skills = td / "inputs/skills"
        empty.mkdir()
        home.mkdir()
        skills.mkdir(parents=True)
        for src in paths:
            dst = skills / src.parent.name / src.name
            dst.parent.mkdir()
            shutil.copyfile(src, dst)
        cfg = home / "box.config.json"
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "GROK_HOME": str(home / "empty-grok-home"),
        }

        def box(*args):
            return subprocess.run(
                [bin, *map(str, args)],
                capture_output=True,
                text=True,
                env=env,
                check=True,
            ).stdout

        box(
            "init",
            "--config",
            cfg,
            "--root",
            td / "inputs",
            "--skills",
            skills,
            "--managed-skills",
            empty,
            "--agent",
            "interval-publisher",
        )
        config = json.loads(cfg.read_text())
        assert all(
            not config["scopes"][s]["roots"] for s in ("memory", "transcripts", "files")
        )
        box("build", "--config", cfg)
        export = td / "export"
        e = json.loads(
            box("export", "--config", cfg, "--out", export, "--license", "Apache-2.0")
        )
        if not e["ok"] or e["findings"] or e["overrides"]:
            raise ValueError("export refused")
        out.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(export / "skills.v5", out / "skills.v5")
        built = Path(config["output"])
        for pname in ("policy.json", "pins.json"):
            shutil.copyfile(built / pname, out / pname)
        return {
            "sha256": e["images"][0]["sha256"],
            "stateRoot": e["images"][0]["stateRoot"],
            "chunks": e["images"][0]["chunks"],
            "privacy_findings": 0,
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--knolo-box", default="knolo-box")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    print(
        json.dumps(build(Path(__file__).resolve().parent, a.knolo_box, a.out), indent=2)
    )
