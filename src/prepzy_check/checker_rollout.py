"""Checker v2 staged rollout: reviewed outcomes and the kill switch (docs/59 section 9).

Checker v2 is off by default and is never advertised. When staff stage it (5% -> 25% -> 100%, by the stable student
hash in flags.py), every judged off-bank check is an `offbank_evidence` row. A reviewer (staff, or a student report that
staff confirm) records what a verdict really was:

    wrong_verdict   the checker said "incorrect" and the working was right, or the line it named is true
    false_alarm     the checker said "correct" and the working was wrong
    confirmed       the reviewer agrees with the verdict

Recording a wrong verdict or a false alarm rolls the flag back AT ONCE (it is paused, so /v1/check takes the v1 path,
which holds anything it cannot prove without a key) and blocks the next stage and any resume until staff resolve it with
a cause and a fix. The bar is zero (owner decision D13); there is no rate to stay under.

    python -m prepzy_check.checker_rollout status
    python -m prepzy_check.checker_rollout record --evidence ID --outcome wrong_verdict --reviewer NAME --note TEXT
    python -m prepzy_check.checker_rollout resolve --audit ID --reviewer NAME --note "cause and fix"
"""
from __future__ import annotations

import argparse
import json
import uuid
from typing import Any

from prepzy_check.flags import Flags

OUTCOMES = ("wrong_verdict", "false_alarm", "confirmed")
STAGE_MIN_JUDGED = {5: 50, 25: 200}      # judged checks needed at a stage before staff raise it (a runbook gate)


class RolloutError(ValueError):
    pass


def record_outcome(db, flags: Flags, evidence_id: str, outcome: str, reviewer: str, *, source: str = "staff",
                   note: str = "") -> dict[str, Any]:
    """Record one reviewed outcome. A wrong verdict or false alarm triggers the kill switch before this returns."""
    if outcome not in OUTCOMES:
        raise RolloutError(f"outcome must be one of {OUTCOMES}")
    if not (reviewer or "").strip():
        raise RolloutError("a reviewer is required")
    ev = db.one("SELECT id, checker_version FROM offbank_evidence WHERE id=?", (evidence_id,))
    if ev is None:
        raise RolloutError("no such evidence record")
    if not str(ev["checker_version"] or "").startswith("checker-v2"):
        raise RolloutError("that record was not judged by Checker v2")
    aid = "cva_" + uuid.uuid4().hex[:12]
    with db.tx() as c:
        c.execute("INSERT OR IGNORE INTO checker_v2_audit(id, evidence_id, outcome, source, reviewer, note, "
                  "checker_version) VALUES (?,?,?,?,?,?,?)",
                  (aid, evidence_id, outcome, source, reviewer.strip(), note[:500], ev["checker_version"]))
    decision = flags.check_checker_v2() if outcome != "confirmed" else None
    return {"audit_id": aid, "outcome": outcome, "kill_switch": decision}


def resolve(db, audit_id: str, reviewer: str, note: str) -> dict[str, Any]:
    if not (note or "").strip():
        raise RolloutError("resolving needs the cause and the fix in a note")
    with db.tx() as c:
        cur = c.execute("UPDATE checker_v2_audit SET resolved=1, resolved_by=?, resolved_note=?, "
                        "resolved_at=datetime('now') WHERE id=? AND resolved=0", (reviewer, note[:500], audit_id))
    if cur.rowcount != 1:
        raise RolloutError("no such unresolved audit row")
    return {"resolved": audit_id}


def status(db, flags: Flags) -> dict[str, Any]:
    f = flags.get("checker_v2")
    judged = db.one("SELECT COUNT(*) AS n FROM offbank_evidence WHERE checker_version LIKE 'checker-v2%'")["n"]
    reviewed = {r["outcome"]: r["n"] for r in db.all(
        "SELECT outcome, COUNT(*) AS n FROM checker_v2_audit GROUP BY outcome")}
    open_ = flags.checker_v2_open_errors()
    return {"flag": {k: f.get(k) for k in ("on", "percent", "paused", "paused_reason", "rolled_back_from")},
            "judged_checks": judged, "reviewed": reviewed, "unresolved": open_,
            "may_raise_stage": not f.get("paused") and not any(open_.values()),
            "next_stage_needs_judged": STAGE_MIN_JUDGED.get(f["percent"])}


def main(argv=None) -> int:
    from prepzy_check.db import Store
    ap = argparse.ArgumentParser(description="Checker v2 rollout review and kill switch")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("record")
    r.add_argument("--evidence", required=True)
    r.add_argument("--outcome", required=True, choices=OUTCOMES)
    r.add_argument("--reviewer", required=True)
    r.add_argument("--note", default="")
    s = sub.add_parser("resolve")
    s.add_argument("--audit", required=True)
    s.add_argument("--reviewer", required=True)
    s.add_argument("--note", required=True)
    a = ap.parse_args(argv)
    db = Store()
    flags = Flags(db)
    if a.cmd == "status":
        out = status(db, flags)
    elif a.cmd == "record":
        out = record_outcome(db, flags, a.evidence, a.outcome, a.reviewer, note=a.note)
    else:
        out = resolve(db, a.audit, a.reviewer, a.note)
    print(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
