"""Command line for the institute pilot kit (library + CLI; not exposed as API routes).

  python whitelabel/pilot_cli.py roster FILE.csv --tenant acme [--default-class batch-7]
         [--roster-file roster.json] [--mode merge|replace] [--apply]
  python whitelabel/pilot_cli.py dashboard --tenant acme --class batch-7
         --db .data/prepzy.db --roster-file roster.json

`roster` is a dry run unless --apply is given. Run with PYTHONPATH=src (or from the repo root).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from class_dashboard import class_dashboard  # noqa: E402
from roster import RosterBook, import_roster  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("roster")
    r.add_argument("file")
    r.add_argument("--tenant", required=True)
    r.add_argument("--default-class")
    r.add_argument("--roster-file")
    r.add_argument("--mode", default="merge", choices=("merge", "replace"))
    r.add_argument("--apply", action="store_true")
    d = sub.add_parser("dashboard")
    d.add_argument("--tenant", required=True)
    d.add_argument("--class", dest="cohort", required=True)
    d.add_argument("--db", required=True)
    d.add_argument("--roster-file", required=True)
    a = p.parse_args(argv)
    if a.cmd == "roster":
        book = RosterBook(a.roster_file)
        text = Path(a.file).read_text(encoding="utf-8")
        rep = import_roster(book, a.tenant, text, default_cohort=a.default_class, mode=a.mode,
                            dry_run=not a.apply)
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    from prepzy_check.cartridge import load_all
    from prepzy_check.db import Store
    root = Path(__file__).resolve().parents[1]
    refs = RosterBook(a.roster_file).members(a.tenant, a.cohort)
    print(json.dumps(class_dashboard(Store(a.db), load_all(root / "cartridges"), refs, a.cohort),
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
