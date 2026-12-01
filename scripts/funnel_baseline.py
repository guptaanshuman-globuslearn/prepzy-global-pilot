"""Counts-only baseline of today's funnel, from a student database (default .data/students.db if present).
No ids, no text: distinct pseudonymous students per step. Prints JSON. `PYTHONPATH=src python scripts/funnel_baseline.py [db]`"""
import json
import sys
from pathlib import Path

from prepzy_check.db import Store


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else next((str(p) for p in Path(".data").glob("*.db")), None)
    if not path or not Path(path).exists():
        print(json.dumps({"database": None, "note": "no student database exists yet; every count is 0"}))
        return
    db = Store(path)
    n = lambda sql: db.one(sql)["n"]  # noqa: E731
    out = {"database": Path(path).name,
           "accounts": n("SELECT COUNT(*) n FROM accounts"),
           "accounts_with_an_answer": n("SELECT COUNT(DISTINCT student) n FROM attempts"),
           "accounts_with_a_fixed_mistake": n("SELECT COUNT(DISTINCT student) n FROM learning_events WHERE correct=1 AND "
                                              "(kind='repair' OR (kind='attempt:remediation:twin' AND independent=1))"),
           "accounts_with_a_transfer_pass": n("SELECT COUNT(DISTINCT student) n FROM learning_events WHERE correct=1 AND "
                                              "independent=1 AND kind='attempt:remediation:transfer'"),
           "paid_accounts": n("SELECT COUNT(DISTINCT student) n FROM subscriptions WHERE status='active'"),
           "note": "counts only; no cohort rule, no age filter; an estimate of the starting point, not a conversion rate"}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
