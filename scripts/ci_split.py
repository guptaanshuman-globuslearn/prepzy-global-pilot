"""Deterministic test sharding for CI (docs/51).

    python scripts/ci_split.py --shards 2 --index 0            # test files of shard 0, one per line
    python scripts/ci_split.py --shards 2 --index 1 --list     # the same with each shard's weight
    python scripts/ci_split.py --shards 2 --check              # every file in exactly one shard (exit 1 if not)

Files are weighted by measured seconds from `tests/.durations.json` ({"tests/test_x.py": seconds}, refreshed
with --record from a `pytest --durations=0 -q` log) and otherwise by file size. Shards are filled greedily,
heaviest file first, into the lightest shard, with ties broken by path, so the same tree always gives the
same split on every runner and Python version. Whole files stay together because module fixtures (one app
per module, Postgres schemas) are per file. tests/e2e is never included (it has its own job).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DURATIONS = ROOT / "tests" / ".durations.json"


def test_files(root: Path = ROOT) -> list[str]:
    tests = root / "tests"
    return sorted(str(p.relative_to(root)) for p in tests.rglob("test_*.py")
                  if "e2e" not in p.relative_to(tests).parts)


def weights(files: list[str], root: Path = ROOT) -> dict[str, float]:
    measured: dict[str, float] = {}
    if DURATIONS.exists():
        measured = json.loads(DURATIONS.read_text(encoding="utf-8"))
    out = {}
    for f in files:
        if f in measured:
            out[f] = float(measured[f])
        else:                                   # unmeasured: about one second per 4 KB of test code
            out[f] = max(0.5, (root / f).stat().st_size / 4096)
    return out


def split(files: list[str], shards: int, w: dict[str, float]) -> list[list[str]]:
    buckets: list[list[str]] = [[] for _ in range(shards)]
    load = [0.0] * shards
    for f in sorted(files, key=lambda f: (-w[f], f)):
        i = min(range(shards), key=lambda k: (load[k], k))
        buckets[i].append(f)
        load[i] += w[f]
    return [sorted(b) for b in buckets]


def record(log: Path) -> dict[str, float]:
    """Per-file seconds from a pytest log run with --durations=0 (setup + call + teardown)."""
    per: dict[str, float] = {}
    rx = re.compile(r"^\s*([\d.]+)s\s+(?:call|setup|teardown)\s+(tests/[^:]+\.py)::")
    for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
        m = rx.match(line)
        if m:
            per[m.group(2)] = round(per.get(m.group(2), 0.0) + float(m.group(1)), 2)
    return dict(sorted(per.items()))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--list", action="store_true", help="print every shard with its weight")
    ap.add_argument("--check", action="store_true", help="verify the split covers each file exactly once")
    ap.add_argument("--record", metavar="LOG", help="write tests/.durations.json from a --durations=0 log")
    a = ap.parse_args(argv)
    if a.record:
        data = record(Path(a.record))
        DURATIONS.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        print(f"recorded {len(data)} files to {DURATIONS.relative_to(ROOT)}")
        return 0
    if a.shards < 1 or not 0 <= a.index < a.shards:
        ap.error("need --shards >= 1 and 0 <= --index < --shards")
    files = test_files()
    w = weights(files)
    parts = split(files, a.shards, w)
    if a.check:
        flat = [f for p in parts for f in p]
        ok = sorted(flat) == files and len(set(flat)) == len(flat)
        print(f"{len(files)} files in {a.shards} shards: {'ok' if ok else 'MISMATCH'}")
        return 0 if ok else 1
    if a.list:
        for i, p in enumerate(parts):
            print(f"# shard {i}: {len(p)} files, weight {sum(w[f] for f in p):.0f}")
            for f in p:
                print(f"{f}\t{w[f]:.1f}")
        return 0
    print("\n".join(parts[a.index]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
