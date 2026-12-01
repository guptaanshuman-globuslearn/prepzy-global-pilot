"""Funnel events (Round 5, contract C3, brief 4.8): about ten allow-listed events from the demo to the first payment,
and a SEPARATE outcome table for the two learning outcomes, derived from the learning ledger and never from a click.

Events (snake_case, `{event, at, subject, anon_id, exam, props}`, small enums only, no free text):

    demo_start  demo_complete  signup  baseline_done  first_check  first_repair_success  transfer_success
    day7_return  upgrade_view  paid

Privacy rules (the same as analytics.py, which this module reuses for identity and consent):
  * adults only by the conservative birth-year rule (Analytics.allowed). Unknown age, under 13 and every possible
    minor record NOTHING. Consent comes first: nothing is written for a student who is not counted, and nothing at all
    exists before sign-up (there is no anonymous endpoint). The demo's own events reach the server only after sign-up,
    through POST /v1/onboarding/demo-attempt, from the hand-off state the visitor chose to carry across (C2).
  * `subject` is the keyed hash of the student id (analytics.subject_key); the raw id is never stored here.
    Erasure deletes both tables by recomputing it (erasure.PSEUDONYMOUS); the export lists them; retention.py
    deletes rows after FUNNEL_DAYS.
  * `anon_id` is optional, 16 to 32 lowercase hex characters made by the browser, and is only accepted on a signed-in
    request. It links the demo steps the visitor chose to carry over; it is never a device fingerprint.
  * Props are small enums per event (EVENTS). Anything else is refused (FunnelError), never stored.

Outcomes (`funnel_outcomes`, one row per subject and outcome, UNIQUE):
  first_repair_success  the first independent correct fresh twin of a mistake (kind attempt:remediation:twin), or the
                        first repaired line of a checked working (kind repair, correct): the first mistake fixed.
  transfer_success      the first independent correct answer on a transfer item (kind attempt:remediation:transfer;
                        a transfer answer whose working was not verified is stored with independent=0 and never counts).
`sync(student)` derives these, and first_check and day7_return, from `learning_events` and is idempotent, so it can be
called from any route. `first_repair_success` is the "first learning loop complete" condition that the upgrade prompts
and the tutor trial read; it reads the ledger, not a flag the client could set.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check import catalog
from prepzy_check import analytics as analytics_mod
from prepzy_check.billing import PLANS
from prepzy_check.db import Store

FUNNEL_DAYS = 396                       # 13 months, like analytics_events
EXAMS = tuple(catalog.LIVE)
DAY7_WINDOW_DAYS = (7, 14)              # the first activity on day 7 up to day 14 after sign-up
_ANON = re.compile(r"^[a-f0-9]{16,32}$")
OUTCOMES = ("first_repair_success", "transfer_success")
UPGRADE_SURFACES = ("pricing", "decision", "prompt", "tutor_trial")
UPGRADE_TRIGGERS = ("manual", "onboarding", "pattern", "due_review", "trial_end")


class FunnelError(ValueError):
    """An event, exam or property that is not on the allow-list."""


# event -> {prop: allowed values}; `client` = may be sent by the signed-in app; `once` = de-duplicate per subject
EVENTS: dict[str, dict[str, Any]] = {
    "demo_start": {"props": {}, "client": True, "once": "ever"},
    "demo_complete": {"props": {"outcome": ("found_error", "all_correct", "cannot_prove")}, "client": True,
                      "once": "ever"},
    "signup": {"props": {"method": ("password", "email_link", "late")}, "client": False, "once": "ever"},
    "baseline_done": {"props": {"questions": tuple(range(1, 13))}, "client": False, "once": "ever"},
    "first_check": {"props": {"result": ("correct", "incorrect", "unknown")}, "client": False, "once": "ever"},
    "first_repair_success": {"props": {"route": ("repair", "twin")}, "client": False, "once": "ever"},
    "transfer_success": {"props": {}, "client": False, "once": "ever"},
    "day7_return": {"props": {}, "client": False, "once": "ever"},
    "upgrade_view": {"props": {"surface": UPGRADE_SURFACES, "trigger": UPGRADE_TRIGGERS}, "client": True,
                     "once": "day"},
    "paid": {"props": {"plan": tuple(sorted(PLANS))}, "client": False, "once": "ever"},
}
CLIENT_EVENTS = frozenset(k for k, v in EVENTS.items() if v["client"])
FUNNEL_ORDER = ("demo_start", "demo_complete", "signup", "baseline_done", "first_check", "first_repair_success",
                "transfer_success", "day7_return", "upgrade_view", "paid")
assert set(FUNNEL_ORDER) == set(EVENTS)


def validate(event: str, props: dict | None, *, exam: str | None = None, anon_id: str | None = None,
             client: bool = False) -> tuple[dict, str | None, str | None]:
    spec = EVENTS.get(event)
    if spec is None:
        raise FunnelError("unknown event")
    if client and not spec["client"]:
        raise FunnelError("this event is recorded by the server, not the app")
    if exam is not None and exam not in EXAMS:
        raise FunnelError("exam is not on the allow-list")
    if anon_id is not None and not (isinstance(anon_id, str) and _ANON.match(anon_id)):
        raise FunnelError("anon_id must be 16 to 32 lowercase hex characters")
    out: dict[str, Any] = {}
    for k, v in dict(props or {}).items():
        allowed = spec["props"].get(k)
        if allowed is None:
            raise FunnelError(f"property {k!r} is not allowed for {event}")
        if isinstance(v, bool):
            v = int(v)
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        if not isinstance(v, (str, int)) or v not in allowed:
            raise FunnelError(f"value not allowed for {event}.{k}")
        out[k] = v
    return out, exam, anon_id


def _fmt(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _parse(s: str | None) -> datetime | None:
    s = (s or "").replace("T", " ")[:19]
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class Funnel:
    def __init__(self, store: Store, analytics: analytics_mod.Analytics, clock=None) -> None:
        self.db = store
        self.analytics = analytics
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # ------------------------------------------------------------------ recording
    def key(self, student: str) -> str:
        return self.analytics.key(student)

    def counted(self, student: str) -> bool:
        """Adults only, consent first (see the module docstring)."""
        return self.analytics.allowed(student)

    def record(self, student: str, event: str, props: dict | None = None, *, exam: str | None = None,
               anon_id: str | None = None, client: bool = False, at: datetime | None = None) -> bool:
        """Store one event if the student may be counted and it is new. True when a row was written. Raises
        FunnelError for anything off the allow-list (checked before consent, so a bad call fails for everyone)."""
        clean, exam, anon_id = validate(event, props, exam=exam, anon_id=anon_id, client=client)
        if event in OUTCOMES:
            raise FunnelError("outcomes are derived from the learning ledger (sync), never recorded as events")
        if not self.counted(student):
            return False
        subject, now = self.key(student), at or self._clock()
        payload = json.dumps(clean, sort_keys=True, separators=(",", ":"))
        once = EVENTS[event]["once"]
        with self.db.tx() as c:
            if once == "ever":
                dup = c.execute("SELECT 1 FROM funnel_events WHERE subject=? AND event=? LIMIT 1",
                                (subject, event)).fetchone()
            else:                                           # "day": the same event and props once per UTC day
                dup = c.execute("SELECT 1 FROM funnel_events WHERE subject=? AND event=? AND props=? AND at>=? LIMIT 1",
                                (subject, event, payload, now.strftime("%Y-%m-%d 00:00:00"))).fetchone()
            if dup:
                return False
            c.execute("INSERT INTO funnel_events(subject, anon_id, event, exam, props, at) VALUES (?,?,?,?,?,?)",
                      (subject, anon_id, event, exam, payload, _fmt(now)))
        return True

    def safe(self, student: str, event: str, props: dict | None = None, **kw) -> None:
        """Server-side hook: the funnel must never break the action it observes."""
        try:
            self.record(student, event, props, **kw)
        except Exception:                                    # noqa: BLE001 - deliberate
            import logging
            logging.getLogger("prepzy.funnel").exception("funnel event dropped: %s", event)

    # ------------------------------------------------------------------ derived from the ledger
    def _first(self, student: str, where: str, args: tuple = ()) -> dict | None:
        row = self.db.one(f"SELECT id, cartridge, kind, correct, at FROM learning_events WHERE student=? AND ({where}) "
                          "ORDER BY at, id LIMIT 1", (student, *args))
        return dict(row) if row else None

    def outcome(self, student: str, name: str) -> dict | None:
        """The stored outcome row (or None). Derives first; never reads anything the client sent."""
        self.sync(student)
        row = self.db.one("SELECT outcome, exam, ledger_event, props, at FROM funnel_outcomes WHERE subject=? "
                          "AND outcome=?", (self.key(student), name))
        return dict(row) if row else None

    REPAIR_WHERE = ("(kind='repair' AND correct=1) OR (kind='attempt:remediation:twin' AND correct=1 AND "
                    "independent=1)")

    def first_loop_done_ledger(self, student: str) -> bool:
        """The first mistake has been fixed, read straight from the ledger (no consent needed: eligibility for a
        guardian-approved minor must not depend on whether analytics may count them)."""
        return self._first(student, self.REPAIR_WHERE) is not None

    def sync(self, student: str) -> list[str]:
        """Derive first_check, first_repair_success, transfer_success and day7_return from learning_events. Idempotent;
        returns what it newly wrote. Nothing is written for a student who is not counted."""
        if not self.counted(student):
            return []
        wrote: list[str] = []
        subject = self.key(student)
        repair = self._first(student, self.REPAIR_WHERE)
        transfer = self._first(student, "kind='attempt:remediation:transfer' AND correct=1 AND independent=1")
        for name, row, props in (
                ("first_repair_success", repair, {"route": "repair" if repair and repair["kind"] == "repair" else "twin"}),
                ("transfer_success", transfer, {})):
            if row is None:
                continue
            exam = row["cartridge"] if row["cartridge"] in EXAMS else None
            with self.db.tx() as c:
                done = c.execute("INSERT OR IGNORE INTO funnel_outcomes(subject, outcome, exam, ledger_event, props, at) "
                                 "VALUES (?,?,?,?,?,?)",
                                 (subject, name, exam, str(row["id"]), json.dumps(props, sort_keys=True),
                                  _fmt(_parse(row["at"]) or self._clock()))).rowcount
            if done:
                wrote.append(name)
        check = self._first(student, "kind='attempt:check'")
        if check and self.record(student, "first_check", {"result": "unknown"},
                                 exam=check["cartridge"] if check["cartridge"] in EXAMS else None,
                                 at=_parse(check["at"])):
            wrote.append("first_check")
        acct = self.db.one("SELECT created FROM accounts WHERE id=?", (student,))
        created = _parse(acct["created"]) if acct else None
        if created:
            lo, hi = (created + timedelta(days=d) for d in DAY7_WINDOW_DAYS)
            back = self._first(student, "at >= ? AND at < ?", (_fmt(lo).replace(" ", "T"), _fmt(hi).replace(" ", "T")))
            if back and self.record(student, "day7_return", exam=back["cartridge"] if back["cartridge"] in EXAMS else None,
                                    at=_parse(back["at"])):
                wrote.append("day7_return")
        return wrote

    # ------------------------------------------------------------------ the report (aggregates only)
    def report(self, weeks: int = 12, now: datetime | None = None) -> dict:
        """Distinct subjects per funnel step over the window, each with n and a Wilson interval against the step
        before it; cells under analytics.MIN_CELL are suppressed. Outcomes come from funnel_outcomes."""
        now = now or self._clock()
        since = _fmt(now - timedelta(weeks=weeks))
        counts: dict[str, int] = {}
        for ev in FUNNEL_ORDER:
            if ev in OUTCOMES:
                n = self.db.one("SELECT COUNT(DISTINCT subject) n FROM funnel_outcomes WHERE outcome=? AND at>=?",
                                (ev, since))["n"]
            else:
                n = self.db.one("SELECT COUNT(DISTINCT subject) n FROM funnel_events WHERE event=? AND at>=?",
                                (ev, since))["n"]
            counts[ev] = int(n)
        steps, prev = [], None
        for ev in FUNNEL_ORDER:
            row: dict[str, Any] = {"event": ev,
                                   "students": counts[ev] if counts[ev] >= analytics_mod.min_cell()
                                   else {"suppressed": True, "n": f"<{analytics_mod.min_cell()}"},
                                   "source": "funnel_outcomes (ledger)" if ev in OUTCOMES else "funnel_events"}
            if prev is not None and ev not in ("demo_start", "demo_complete", "signup"):
                row["of_previous"] = analytics_mod.rate(min(counts[ev], counts[prev]), counts[prev])
            steps.append(row)
            prev = ev
        return {"weeks": weeks, "since": since, "steps": steps,
                "definitions": {
                    "population": "Adult accounts only (conservative birth-year rule). Pseudonymous; cells under "
                                  f"{analytics_mod.min_cell()} students are suppressed.",
                    "first_repair_success": "from the learning ledger: the first independent correct fresh twin or "
                                            "the first repaired line",
                    "transfer_success": "from the learning ledger: an independent correct transfer answer",
                    "day7_return": f"first learning activity between day {DAY7_WINDOW_DAYS[0]} and day "
                                   f"{DAY7_WINDOW_DAYS[1]} after sign-up",
                    "ratios": "each step is compared with the step before it only as a rough drop-off; the steps are "
                              "not a strict sequence (a student can pay without a transfer)"}}
