#!/usr/bin/env python3
"""Regenerate (or --check) every committed English bank, manifest, catalog and prompt file.

Run from the repository root:  PYTHONPATH=src python scripts/build_english_banks.py [--check]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prepzy_check.english_bank import build_english_files  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if committed files differ")
    a = ap.parse_args()
    stale = []
    for rel, text in build_english_files().items():
        path = ROOT / rel
        if a.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(rel)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    if a.check and stale:
        print("stale files:", *stale, sep="\n  ")
        return 1
    print("ok" if a.check else "written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
