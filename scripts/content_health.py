"""Weekly content health report for staff (backlog section 9; src/prepzy_check/content_health.py). Read-only.

    PYTHONPATH=src python scripts/content_health.py                       # DATABASE_URL (else PREPZY_DB), last 7 days
    PYTHONPATH=src python scripts/content_health.py --days 14 --json --out reports/content_health.json
    PYTHONPATH=src python scripts/content_health.py --url "$DATABASE_URL"

Aggregates only, adults only, groups under analytics.MIN_CELL students hidden. Exit 0 always when it ran (a flagged
item is a work item for content staff, not an outage); exit 2 when the database could not be read.
Keep the output inside staff storage: it names items, not students, but it is still internal.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", help="database URL (default: DATABASE_URL, else PREPZY_DB)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    from prepzy_check import content_health
    from prepzy_check.db import Store
    try:
        db = Store(url=a.url, migrate=False) if a.url else Store(migrate=False)
        report = content_health.build(db, days=a.days)
    except Exception as e:                                   # noqa: BLE001 - report the type, never a URL
        print(f"content health: could not read the database ({type(e).__name__})", file=sys.stderr)
        return 2
    body = json.dumps(report, indent=1) if a.json else content_health.text(report)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(body + "\n", encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
