#!/usr/bin/env python3
"""Bind a complete private release after upload. Never put a token in packs.json."""
import json
from pathlib import Path
import subprocess
import sys

REPO = "petrpopov/kdrport-hd"
CATALOG = Path(__file__).resolve().parents[1] / "packs.json"


def bind(catalog, assets):
    by_name = {asset["name"]: asset for asset in assets}
    for pack in catalog["packs"]:
        for part in pack["layers"]:
            asset = by_name[part["file"]]
            if (asset["state"] != "uploaded" or asset["size"] != part["size"]
                    or asset["digest"] != "sha256:" + part["sha256"]):
                raise ValueError(f"Release differs from local build: {part['file']}")
            part["url"] = f"https://api.github.com/repos/{REPO}/releases/assets/{int(asset['id'])}"


if __name__ == "__main__":
    tag, = sys.argv[1:]
    catalog = json.loads(CATALOG.read_text())
    release = json.loads(subprocess.check_output(
        ["gh", "api", f"repos/{REPO}/releases/tags/{tag}"]))
    bind(catalog, release["assets"])
    CATALOG.write_text(json.dumps(catalog, indent=2) + "\n")
