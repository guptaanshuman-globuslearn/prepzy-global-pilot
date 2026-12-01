"""Learning-state context for Ask Prepzy (Round 4 brief 4.4b).

The assistant used to know only a count of open mistakes. This builds the structured facts it may use to be
specific ("your sign error came back twice; two clean reviews and one transfer item to go"): which patterns are
open and in what state, the last three evidence events, the reviews that are due, and how much help the student has
taken lately. Every value is a name from Prepzy's own library, a state label, a number or a date. It is never the
student's own text (their working, their typed answers, their messages), so a prompt-injection cannot ride in on it,
and it is produced by code from the ledger, not inferred by a model.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check import misconceptions as mc

STATE_LABELS = {"detected": "spotted once", "diagnosed": "diagnosed", "practising": "being fixed",
                "review_due": "review due", "reopened": "came back", "provisionally_mastered": "nearly fixed",
                "mastered": "fixed"}
OPEN_STATES = ("reopened", "review_due", "diagnosed", "practising", "detected", "provisionally_mastered")
KIND_LABELS = {"attempt:practice": "practice", "attempt:mock": "mock", "attempt:check": "working check",
               "attempt:remediation": "fix practice", "attempt:remediation:review": "delayed review",
               "attempt:remediation:transfer": "transfer check", "attempt:remediation:retention": "retention check",
               "attempt:remediation:twin": "fix practice"}


def _name(row) -> str:
    m = mc.get(row["misconception"]) if row["misconception"] else None
    return m.name if m else str(row["skill"]).replace("_", " ")


def learning_state(db, student: str, now: datetime | None = None, limit: int = 5) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    out: dict[str, Any] = {"open_patterns": [], "recent_evidence": [], "reviews_due": [], "help_last_7_days": {}}
    try:
        rows = db.all("SELECT id, cartridge, skill, misconception, state, occurrences, streak, review_due, reopened, "
                      "last_seen FROM mistakes WHERE student=? AND state IN (%s) ORDER BY CASE state WHEN 'reopened' "
                      "THEN 0 WHEN 'review_due' THEN 1 WHEN 'diagnosed' THEN 2 WHEN 'practising' THEN 3 WHEN "
                      "'detected' THEN 4 ELSE 5 END, last_seen DESC LIMIT ?" % ",".join("?" for _ in OPEN_STATES),
                      (student, *OPEN_STATES, limit))
        for r in rows:
            item = {"pattern": _name(r), "exam": r["cartridge"], "state": STATE_LABELS.get(r["state"], r["state"]),
                    "times_seen": int(r["occurrences"]), "clean_in_a_row": int(r["streak"]),
                    "came_back": int(r["reopened"] or 0), "last_seen": str(r["last_seen"])[:10]}
            out["open_patterns"].append(item)
            due = r["review_due"]
            if due and str(due) <= now.isoformat():
                out["reviews_due"].append({"pattern": item["pattern"], "due": str(due)[:10]})
        ev = db.all("SELECT kind, correct, independent, misconception, skill, at FROM learning_events WHERE student=? "
                    "AND kind LIKE 'attempt:%' ORDER BY at DESC, id DESC LIMIT 3", (student,))
        for e in ev:
            out["recent_evidence"].append({
                "kind": KIND_LABELS.get(e["kind"], "attempt"), "correct": bool(e["correct"]),
                "on_own": None if e["independent"] is None else bool(e["independent"]),
                "pattern": (mc.get(e["misconception"]).name if e["misconception"] and mc.get(e["misconception"]) else None),
                "skill": str(e["skill"] or "").replace("_", " ") or None, "on": str(e["at"])[:10]})
        since = (now - timedelta(days=7)).isoformat()
        help_rows = db.all("SELECT kind, COUNT(*) n FROM learning_events WHERE student=? AND kind LIKE 'chat:%' AND "
                           "at >= ? GROUP BY kind", (student, since))
        out["help_last_7_days"] = {r["kind"].split(":", 1)[1]: int(r["n"]) for r in help_rows}
    except Exception:                                      # noqa: BLE001 - no ledger yet (new account): empty state
        pass
    return out
