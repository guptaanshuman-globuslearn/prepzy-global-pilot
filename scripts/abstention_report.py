"""Abstention report: share of typed lines proved wrong / proved right / abstained, by exam and bank vs off-bank
question, from consented student data. Report only; never changes the checker. Prints aggregates (no ids, no text).

  PYTHONPATH=src python scripts/abstention_report.py [--db .data/students.db] [--min-cell 5] [--json]
  PYTHONPATH=src python scripts/abstention_report.py --fixture tests/fixtures/abstention_sessions.json --min-cell 1

--fixture loads a JSON file into a throwaway in-memory database (no real data is read)."""
import argparse
import json
import sys
from pathlib import Path

from prepzy_check import abstention_report as A
from prepzy_check.db import Store


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", help="student database (default: first .data/*.db)")
    ap.add_argument("--fixture", help="fixture JSON to load into an in-memory database instead of a real one")
    ap.add_argument("--min-cell", type=int, default=A.MIN_CELL_DEFAULT)
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    a = ap.parse_args(argv)
    if a.fixture:
        store = Store(":memory:")
        A.load_fixture(store, json.loads(Path(a.fixture).read_text(encoding="utf-8")))
    else:
        path = a.db or next((str(p) for p in Path(".data").glob("*.db")), None)
        if not path or not Path(path).exists():
            print("no student database found; nothing to report", file=sys.stderr)
            return 1
        store = Store(path)
    report = A.build_report(store, min_cell=a.min_cell)
    print(json.dumps(report, indent=2) if a.json else A.format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
