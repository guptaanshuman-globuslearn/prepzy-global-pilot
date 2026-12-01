"""Test stages: fast / standard / nightly (docs/51 section 2a).

    python scripts/test_stages.py --check          # stages.json is consistent with the tree (exit 1 if not)
    python scripts/test_stages.py --list           # every test file with its stage and measured seconds, if any
    python scripts/test_stages.py --expr standard  # the pytest -m expression of a stage

Stage membership is per file and lives in tests/stages.json: files listed under "standard" or "nightly" carry that
marker (tests/conftest.py adds it at collection); every other file under tests/ (except tests/e2e) is `fast`.
The stage commands are cumulative:

    fast      pytest -m fast
    standard  pytest -m "fast or standard"
    nightly   pytest -m "fast or standard or nightly"     (the whole suite except e2e and quarantine)

The seconds in stages.json are measured values from the date in its "measured" note, for the listed files only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGES_FILE = ROOT / "tests" / "stages.json"
EXPR = {"fast": "fast", "standard": "fast or standard", "nightly": "fast or standard or nightly"}


def test_files() -> list[str]:
    tests = ROOT / "tests"
    return sorted(p.relative_to(ROOT).as_posix() for p in tests.rglob("test_*.py")
                  if "e2e" not in p.relative_to(tests).parts)


def load() -> dict:
    return json.loads(STAGES_FILE.read_text(encoding="utf-8"))


def stage_of(path: str, data: dict | None = None) -> str:
    data = data or load()
    for stage in ("nightly", "standard"):
        if path in data.get(stage, {}):
            return stage
    return "fast"


def problems() -> list[str]:
    data = load()
    files = set(test_files())
    out = []
    for stage in ("standard", "nightly"):
        for f in data.get(stage, {}):
            if f not in files:
                out.append(f"{stage}: {f} does not exist (or is an e2e file)")
    both = set(data.get("standard", {})) & set(data.get("nightly", {}))
    out += [f"{f} is listed in both standard and nightly" for f in sorted(both)]
    for stage in ("standard", "nightly"):
        for f, secs in data.get(stage, {}).items():
            if not isinstance(secs, (int, float)) or secs < 0:
                out.append(f"{stage}: {f} needs a measured number of seconds")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--expr", choices=sorted(EXPR))
    a = ap.parse_args(argv)
    if a.expr:
        print(EXPR[a.expr])
        return 0
    if a.list:
        data = load()
        for f in test_files():
            s = stage_of(f, data)
            print(f"{s:9} {data.get(s, {}).get(f, ''):>6}  {f}")
        return 0
    bad = problems()
    for b in bad:
        print("stages.json:", b)
    if not bad:
        data = load()
        n = {s: sum(1 for f in test_files() if stage_of(f, data) == s) for s in EXPR}
        print(f"stages ok: {n['fast']} fast, {n['standard']} standard, {n['nightly']} nightly files")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
