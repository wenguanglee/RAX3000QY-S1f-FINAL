#!/usr/bin/env python3
"""Verify all 130 offline build dependencies against dl.json (SHA256)."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DL = ROOT / "dl.json"
DEST = ROOT / "source" / "dl"


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    expected = json.loads(DL.read_text(encoding="utf-8"))
    missing, bad = [], []
    for name, want in sorted(expected.items()):
        p = DEST / name
        if not p.is_file():
            missing.append(name)
            continue
        got = sha256(p)
        if got != want:
            bad.append((name, got, want))
    ok = len(expected) - len(missing) - len(bad)
    print(f"DL_TOTAL {len(expected)} OK {ok} MISSING {len(missing)} BAD {len(bad)}")
    for name in missing:
        print("DL_MISSING", name)
    for name, got, want in bad:
        print("DL_BAD_HASH", name, got, want)
    return 0 if not missing and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
