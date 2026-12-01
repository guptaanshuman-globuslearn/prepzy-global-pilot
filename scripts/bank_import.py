"""Load a bank export into a database: python scripts/bank_import.py --db <url> [--from bank_export/] [--dry-run] [--prune]

<url>: sqlite:///bank.db, postgresql://user:pw@host/db (needs psycopg) or mysql://user:pw@host/db (needs pymysql).
Idempotent: rows are keyed by (cartridge, uid) and rewritten only when their content_hash changed (docs/QUESTION_BANK_DATABASE.md).
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import bank_db  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=os.environ.get("PREPZY_BANK_DB_URL"), help="database URL (default: $PREPZY_BANK_DB_URL)")
    ap.add_argument("--from", dest="src", type=Path, default=ROOT / "bank_export", help="export folder (default: bank_export/)")
    ap.add_argument("--dry-run", action="store_true", help="report what would change; write nothing")
    ap.add_argument("--prune", action="store_true", help="also delete rows the export no longer contains")
    ap.add_argument("--json", action="store_true", help="print the full report as JSON")
    a = ap.parse_args(argv)
    if not a.db:
        ap.error("--db or PREPZY_BANK_DB_URL is required")
    db = bank_db.BankDB(a.db)
    try:
        rep = bank_db.import_package(db, a.src, dry_run=a.dry_run, prune=a.prune)
    finally:
        db.close()
    if a.json:
        print(json.dumps(rep, indent=1, sort_keys=True))
    else:
        tot = {k: sum(c["items"][k] for c in rep["cartridges"].values()) for k in ("insert", "update", "unchanged", "stale")}
        print(("DRY RUN: " if a.dry_run else "") + f"items insert={tot['insert']} update={tot['update']} unchanged={tot['unchanged']} "
              f"stale={tot['stale']}; bank_hash {'recorded' if rep['hash_recorded'] else 'NOT recorded'} ({rep['bank_hash'][:12]})")
        if rep["stale"] and not rep["pruned"] and not a.dry_run:
            print("rows exist that the export no longer has; re-run with --prune so the database matches it", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
