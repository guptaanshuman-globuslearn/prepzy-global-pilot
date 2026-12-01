"""The static demo's hand-off (Round 5 contract C2): POST /v1/onboarding/demo-attempt.

The pre-sign-up demo (web/site/demo_pack.json, a verified static pack, no model, no live checker) leaves one small
record in the browser, `prepzy.demo.v1`: {sample_id, exam, ran_at, outcome, first_wrong_line, misconception_id}. After
sign-up, and only once the account has cleared the consent rules, the app posts it once. This module validates it and
stores it in `demo_attempts` with source='demo'.

  * Idempotent: one row per (account, sample_id); a repeat answers `duplicate: true` and changes nothing.
  * Never evidence: the row is written to its own table, never to attempts or learning_events, so it cannot reach the
    mastery model or the ledger, and the app never shows it as the student's own working.
  * Consent first and adults only: the student must be cleared by the AI-processing rules (consent.student_status ==
    ALLOWED, which also covers a guardian-approved minor) and have accepted the current Terms and Privacy versions.
    The funnel events (demo_start, demo_complete) are written only for a counted adult (funnel_events.py).
  * No free text: every field is an enum, a bounded integer or a pattern-checked identifier.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from prepzy_check import catalog, consent
from prepzy_check.funnel_events import Funnel, FunnelError

OUTCOMES = ("found_error", "all_correct", "cannot_prove")
_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{2,39}$")
_MIS = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,79}$")
PACK = Path(__file__).resolve().parents[2] / "web" / "site" / "demo_pack.json"


class DemoAttemptError(ValueError):
    pass


def pack_ids(path: Path | None = None) -> set[str] | None:
    """Sample ids in the built demo pack, or None when the pack is not built (the shape check still applies)."""
    try:
        data = json.loads((path or PACK).read_text())
        return {str(s["sample_id"]) for s in data.get("samples", [])}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def validate(body: dict, now: datetime | None = None, pack: set[str] | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    sid, exam, outcome = body.get("sample_id"), body.get("exam"), body.get("outcome")
    if not isinstance(sid, str) or not _ID.match(sid):
        raise DemoAttemptError("sample_id is not a valid demo sample id")
    if pack is not None and sid not in pack:
        raise DemoAttemptError("unknown demo sample")
    if exam not in catalog.LIVE:
        raise DemoAttemptError("exam is not one of the open exams")
    if outcome not in OUTCOMES:
        raise DemoAttemptError("outcome is not allowed")
    line = body.get("first_wrong_line")
    if line is not None and (isinstance(line, bool) or not isinstance(line, int) or not 1 <= line <= 40):
        raise DemoAttemptError("first_wrong_line must be a whole number from 1 to 40")
    if (outcome == "found_error") != (line is not None):
        raise DemoAttemptError("first_wrong_line is given exactly when an error was found")
    mis = body.get("misconception_id")
    if mis is not None and (not isinstance(mis, str) or not _MIS.match(mis)):
        raise DemoAttemptError("misconception_id is not a valid identifier")
    ran = body.get("ran_at")
    ran_dt = None
    if ran is not None:
        try:
            ran_dt = datetime.fromisoformat(str(ran).replace("Z", "+00:00"))
            ran_dt = ran_dt if ran_dt.tzinfo else ran_dt.replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise DemoAttemptError("ran_at must be an ISO 8601 time") from exc
        if ran_dt > now + timedelta(days=1):
            raise DemoAttemptError("ran_at is in the future")
    anon = body.get("anon_id")
    anon = anon if isinstance(anon, str) and re.match(r"^[a-f0-9]{16,32}$", anon) else None
    return {"sample_id": sid, "exam": exam, "outcome": outcome, "first_wrong_line": line, "misconception_id": mis,
            "ran_at": ran_dt, "anon_id": anon}


def cleared(store, student: str) -> str | None:
    """None when the account may hand the demo result over, else the reason (consent first)."""
    if consent.student_status(store, student) != consent.ALLOWED:
        return "age_or_consent"
    if consent.terms_required() and consent.legal_status(store, student)["required"]:
        return "terms_not_accepted"
    return None


def record(store, funnel: Funnel, student: str, body: dict, pack: set[str] | None = None) -> dict:
    """Store the demo result once. Raises DemoAttemptError for a bad body; the caller checks `cleared` first."""
    now = datetime.now(timezone.utc)
    v = validate(body, now, pack)
    ran = (v["ran_at"] or now).astimezone(timezone.utc)
    with store.tx() as c:
        fresh = c.execute("INSERT OR IGNORE INTO demo_attempts(student, sample_id, exam, outcome, first_wrong_line, "
                          "misconception_id, ran_at, source) VALUES (?,?,?,?,?,?,?,'demo')",
                          (student, v["sample_id"], v["exam"], v["outcome"], v["first_wrong_line"],
                           v["misconception_id"], ran.strftime("%Y-%m-%d %H:%M:%S"))).rowcount
    if fresh:
        try:
            funnel.safe(student, "demo_start", exam=v["exam"], anon_id=v["anon_id"], at=ran)
            funnel.safe(student, "demo_complete", {"outcome": v["outcome"]}, exam=v["exam"], at=ran)
        except FunnelError:                                    # a malformed anon_id never blocks the hand-off
            pass
    return {"recorded": bool(fresh), "duplicate": not fresh, "source": "demo", "counts_as_evidence": False,
            "note": "This was the site demo. It is not part of your own working and does not change your estimates."}
