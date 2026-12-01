"""Privacy-safe product analytics: a fixed list of events, pseudonymous keys, adults only, aggregates out.

What is recorded
  * Only the events in EVENTS. Each event has its own allow-list of properties, and every property value
    is one of a small fixed set (enums or small ints). There is no free text anywhere: no question ids,
    no answers, no page URLs, no IP address, no user agent, no device or browser details, and no
    third-party script. Unknown events or properties are rejected (AnalyticsError), never stored.
  * Most events are recorded on the server where the action already happens (sign-up, an answer checked,
    a misconception shown, a fix drill started / completed, a plan day reached, a checkout started, a
    purchase fulfilled). Only CLIENT_EVENTS (`onboarding_step`, `weekly_report_seen`, `no_line_found`) may come from the
    app, through `POST /v1/events` (signed in, rate-limited to CLIENT_EVENTS_PER_HOUR).
  * Timestamps are UTC to the second ('YYYY-MM-DD HH:MM:SS'), which the time-to-first-misconception and
    24-hour activation metrics need.

The pseudonymous key (`subject`)
  * subject = "a_" + HMAC-SHA256(secret, "analytics|" + student_id), first 32 hex characters. The raw
    student id is never stored in `analytics_events`. The secret is PREPZY_ANALYTICS_SECRET when set
    (16+ characters), otherwise the auth secret (PREPZY_AUTH_SECRET); see `analytics_secret`.
  * The key is stable (no rotation), so per-student funnels and cohorts work. Erasure recomputes it from
    the student id and deletes the rows (erasure.PSEUDONYMOUS). If the secret is ever changed, older rows
    can no longer be linked to anyone, including by erasure; they then simply age out under retention.

Consent (decided conservatively; change RECORD_CONSENTED_MINORS to revisit)
  * Events are recorded only for students who are adults by the conservative birth-year rule used by the
    AI gate (consent.py: `year - birth_year - 1 > 18`). Unknown age, under 13 and every possible minor
    record NOTHING, not even aggregate counters. The guardian consent text (consent.CONSENT_TEXT_VERSION
    2026-11-v1) covers AI features, not product analytics, so a guardian's consent does not switch analytics
    on either. If the consent text is extended to cover analytics, set RECORD_CONSENTED_MINORS = True.
  * Consequence: every metric describes adult accounts only. Students who give an adult birth year later
    (SSO accounts, /v1/me/age) get a `signup` event back-dated to the account's creation time, so they still
    enter their sign-up cohort.

Retention and data rights
  * retention.py deletes events older than ANALYTICS_EVENT_DAYS (13 months: a full year-on-year
    comparison plus a month of slack).
  * erasure.py deletes a student's events on account erasure; the export includes them (they are
    personal data even though pseudonymous, so the access right covers them).

Metrics (`metrics`, served at /v1/admin/metrics) are aggregates only: every rate carries a Wilson 95%
interval and its n, and any cell with fewer than MIN_CELL students is suppressed.
"""

from __future__ import annotations

import contextvars
import hashlib
import hmac
import json
import math
import os
import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

from prepzy_check import consent
from prepzy_check.billing import PLANS
from prepzy_check.db import Store
from prepzy_check.intelligence import wilson
from prepzy_check.retention import ANALYTICS_EVENT_DAYS  # noqa: F401 - the one place the period is set

MIN_CELL = 5                          # suppress any cell with fewer students than this

_PILOT_MIN_CELL: contextvars.ContextVar[int | None] = contextvars.ContextVar("prepzy_pilot_min_cell", default=None)


def min_cell() -> int:
    """The smallest group shown. Always MIN_CELL, except inside the staff-only pilot metrics route when the Owner
    turned on the audited CMS setting `pilot.small_cells` (cms_control_routes.pilot_metrics). Exports, public
    pages and every other route never set the override, so they keep MIN_CELL."""
    over = _PILOT_MIN_CELL.get()
    return MIN_CELL if over is None else over
CLIENT_EVENTS_PER_HOUR = 60           # POST /v1/events, per student
PLAN_DAY_ANSWERS = 10                 # checked answers in one UTC day that make a "plan day" (student has a goal)
PLAN_ADHERENT_DAYS = 3                # plan days in a week that count as "kept to the plan"
RECORD_CONSENTED_MINORS = False       # see the module docstring
WINDOW_WEEKS = 12                     # default reporting window


class AnalyticsError(ValueError):
    """An event or property that is not on the allow-list."""


@dataclass(frozen=True)
class Spec:
    props: dict[str, tuple] = field(default_factory=dict)
    client: bool = False              # may be sent by the app through POST /v1/events
    once: str | None = None           # None, "ever", "day" or "week": de-duplicate per subject (+ props)


_PLAN_IDS = tuple(sorted(PLANS))
_SOURCES = ("practice", "fix", "typed", "photo", "photo_confirmed", "transcription_photo", "transcription_pdf",
            "transcription_ink")   # v0.22.1: every check modality is attributed to its own source

EVENTS: dict[str, Spec] = {
    "signup": Spec({"method": ("password", "email_link", "late")}, once="ever"),
    "onboarding_step": Spec({"step": tuple(range(1, 11)), "action": ("view", "skip", "finish")},
                            client=True, once="ever"),
    "answer_checked": Spec({"source": _SOURCES, "correct": (0, 1)}),
    "misconception_shown": Spec({"source": _SOURCES}),
    "fix_drill_started": Spec({}),
    "fix_drill_completed": Spec({"outcome": ("review_due", "provisionally_mastered", "mastered")}),
    "plan_set": Spec({"hours": ("under_3", "3_to_6", "6_to_10", "over_10")}),
    "plan_day_done": Spec({}, once="day"),
    "checkout_started": Spec({"plan": _PLAN_IDS}),
    "purchase": Spec({"plan": _PLAN_IDS}),
    "weekly_report_seen": Spec({"has_items": (0, 1)}, client=True, once="week"),
    # R7 step 4: the check proved the working wrong but could not locate a line. `shown` when the "I can't pin down the line"
    # panel appears, then which next step the student took. Enums only, no text; counted so a dead end shows up in the data.
    "no_line_found": Spec({"action": ("shown", "compare", "similar", "ask")}, client=True),
}
CLIENT_EVENTS = frozenset(k for k, v in EVENTS.items() if v.client)
PLAN_ID_BY_NAME = {p.name: p.id for p in PLANS.values()}


def analytics_secret(auth_secret: bytes, env=None) -> bytes:
    env = env if env is not None else os.environ
    own = (env.get("PREPZY_ANALYTICS_SECRET") or "").strip()
    return own.encode() if len(own) >= 16 else auth_secret


def subject_key(secret: bytes, student: str) -> str:
    """The pseudonymous analytics key for a student. Never the raw id; not reversible without the secret."""
    return "a_" + hmac.new(secret, f"analytics|{student}".encode(), hashlib.sha256).hexdigest()[:32]


def hours_bucket(hours: float) -> str:
    return "under_3" if hours < 3 else "3_to_6" if hours <= 6 else "6_to_10" if hours <= 10 else "over_10"


def validate(event: str, props: dict | None, *, client: bool = False) -> dict:
    """The props, normalised, or AnalyticsError. Client calls may only send CLIENT_EVENTS."""
    spec = EVENTS.get(event)
    if spec is None:
        raise AnalyticsError("unknown event")
    if client and not spec.client:
        raise AnalyticsError("this event is recorded by the server, not the app")
    props = dict(props or {})
    out: dict[str, Any] = {}
    for k, v in props.items():
        allowed = spec.props.get(k)
        if allowed is None:
            raise AnalyticsError(f"property {k!r} is not allowed for {event}")
        if isinstance(v, bool):
            v = int(v)
        if isinstance(v, float) and v.is_integer():
            v = int(v)
        if not isinstance(v, (str, int)) or v not in allowed:
            raise AnalyticsError(f"value not allowed for {event}.{k}")
        out[k] = v
    return out


def _fmt(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _parse(s: str) -> datetime:
    s = (s or "").replace("T", " ")[:19]
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def _iso_week(t: datetime) -> str:
    y, w, _ = t.isocalendar()
    return f"{y}-W{w:02d}"


class Analytics:
    def __init__(self, store: Store, secret: bytes, clock=None) -> None:
        self.db = store
        self.secret = secret
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # ------------------------------------------------------------------ identity and consent
    def key(self, student: str) -> str:
        return subject_key(self.secret, student)

    def allowed(self, student: str) -> bool:
        """Adults only (conservative birth-year rule); see the module docstring."""
        row = self.db.one("SELECT birth_year, guardian_consent_at, created FROM accounts WHERE id=?", (student,))
        if row is None or row["birth_year"] is None:
            return False
        status = consent.external_processing_status(row["birth_year"], row["guardian_consent_at"],
                                                    self._clock().year)
        if status != consent.ALLOWED:
            return False
        adult = self._clock().year - int(row["birth_year"]) - 1 > consent.ADULT_AGE
        return adult or RECORD_CONSENTED_MINORS

    # ------------------------------------------------------------------ recording
    def record(self, student: str, event: str, props: dict | None = None, *, client: bool = False) -> bool:
        """Store one event if this student may be counted. Returns True when a row was written.
        Raises AnalyticsError for anything off the allow-list (checked before consent, so a bad call
        fails the same way for everyone)."""
        clean = validate(event, props, client=client)
        if not self.allowed(student):
            return False
        subject = self.key(student)
        now = self._clock()
        payload = json.dumps(clean, sort_keys=True, separators=(",", ":"))
        with self.db.tx() as c:
            if event != "signup":
                self._ensure_signup(c, student, subject)
            if not self._fresh(c, subject, event, payload, EVENTS[event].once, now):
                return False
            c.execute("INSERT INTO analytics_events(subject, event, props, at) VALUES (?,?,?,?)",
                      (subject, event, payload, _fmt(now)))
        return True

    def _fresh(self, c, subject: str, event: str, payload: str, once: str | None, now: datetime) -> bool:
        if once is None:
            return True
        if once == "ever":
            since = "0000-00-00 00:00:00"
            match_props = event != "signup"           # one signup per subject, whatever its method
        elif once == "day":
            since, match_props = now.strftime("%Y-%m-%d 00:00:00"), True
        else:                                         # ISO week, Monday 00:00 UTC
            monday = (now - timedelta(days=now.weekday())).date()
            since, match_props = f"{monday.isoformat()} 00:00:00", True
        sql = "SELECT 1 FROM analytics_events WHERE subject=? AND event=? AND at>=?"
        args: tuple = (subject, event, since)
        if match_props:
            sql += " AND props=?"
            args += (payload,)
        return c.execute(sql + " LIMIT 1", args).fetchone() is None

    def _ensure_signup(self, c, student: str, subject: str) -> None:
        """Anchor the subject in its sign-up cohort the first time it may be counted."""
        if c.execute("SELECT 1 FROM analytics_events WHERE subject=? AND event='signup' LIMIT 1",
                     (subject,)).fetchone():
            return
        row = c.execute("SELECT created FROM accounts WHERE id=?", (student,)).fetchone()
        try:
            at = _fmt(_parse(row["created"])) if row and row["created"] else _fmt(self._clock())
        except ValueError:
            at = _fmt(self._clock())
        c.execute("INSERT INTO analytics_events(subject, event, props, at) VALUES (?,?,?,?)",
                  (subject, "signup", '{"method":"late"}', at))

    def enroll(self, student: str) -> None:
        """Put a student who has just become countable (age given later) into their sign-up cohort."""
        try:
            if self.allowed(student):
                with self.db.tx() as c:
                    self._ensure_signup(c, student, self.key(student))
        except Exception:                              # noqa: BLE001 - never fail the caller
            pass

    def safe(self, student: str, event: str, props: dict | None = None) -> None:
        """Server-side hooks: analytics must never break the action it observes."""
        try:
            self.record(student, event, props)
        except Exception:                              # noqa: BLE001 - deliberate: never fail the caller
            import logging
            logging.getLogger("prepzy.analytics").exception("analytics event dropped: %s", event)

    def client_events_last_hour(self, student: str) -> int:
        since = _fmt(self._clock() - timedelta(hours=1))
        marks = ",".join("?" * len(CLIENT_EVENTS))
        return self.db.one(f"SELECT COUNT(*) n FROM analytics_events WHERE subject=? AND at>=? AND event IN ({marks})",
                           (self.key(student), since, *sorted(CLIENT_EVENTS)))["n"]

    # ------------------------------------------------------------------ hook helpers
    def answer(self, student: str, source: str, correct: bool, misconception: str | None) -> None:
        """An answer was checked (and maybe a misconception shown); also marks a plan day."""
        self.safe(student, "answer_checked", {"source": source, "correct": int(bool(correct))})
        if misconception:
            self.safe(student, "misconception_shown", {"source": source})
        try:
            self._maybe_plan_day(student)
        except Exception:                              # noqa: BLE001
            pass

    def _maybe_plan_day(self, student: str) -> None:
        if not self.allowed(student):
            return
        has_goal = self.db.one("SELECT 1 FROM goals WHERE student=?", (student,))
        if has_goal is None:
            return
        today = self._clock().strftime("%Y-%m-%d 00:00:00")
        n = self.db.one("SELECT COUNT(*) n FROM analytics_events WHERE subject=? AND event='answer_checked' "
                        "AND at>=?", (self.key(student), today))["n"]
        if n >= PLAN_DAY_ANSWERS:
            self.safe(student, "plan_day_done")

    # ------------------------------------------------------------------ data rights
    def export(self, student: str) -> list[dict]:
        return [{"event": r["event"], "props": json.loads(r["props"] or "{}"), "at": r["at"]}
                for r in self.db.all("SELECT event, props, at FROM analytics_events WHERE subject=? ORDER BY id",
                                     (self.key(student),))]

    # ------------------------------------------------------------------ metrics
    def metrics(self, memory=None, weeks: int = WINDOW_WEEKS, now: datetime | None = None) -> dict:
        return compute_metrics(self.db, memory, weeks=weeks, now=now or self._clock())


# ---------------------------------------------------------------------------------------------- metrics
def rate(k: int, n: int) -> dict:
    """A proportion with its Wilson 95% interval and n, or a suppressed cell when n < min_cell()."""
    if n < min_cell():
        return {"suppressed": True, "n": f"<{min_cell()}"}
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4), "interval": [round(lo, 4), round(hi, 4)]}


def mean_cell(values: list[float]) -> dict:
    """Mean with a normal-approximation 95% interval, median and n; suppressed when n < min_cell()."""
    n = len(values)
    if n < min_cell():
        return {"suppressed": True, "n": f"<{min_cell()}"}
    m = statistics.fmean(values)
    sd = statistics.stdev(values) if n > 1 else 0.0
    h = 1.96 * sd / math.sqrt(n)
    return {"n": n, "mean": round(m, 2), "median": round(statistics.median(values), 2),
            "interval": [round(max(0.0, m - h), 2), round(m + h, 2)]}


def median_cell(values: list[float]) -> dict:
    n = len(values)
    if n < min_cell():
        return {"suppressed": True, "n": f"<{min_cell()}"}
    return {"n": n, "median": round(statistics.median(values), 1),
            "p25": round(_quantile(values, 0.25), 1), "p75": round(_quantile(values, 0.75), 1)}


def _quantile(values: list[float], q: float) -> float:
    s = sorted(values)
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _monday(t: datetime) -> datetime:
    d = (t - timedelta(days=t.weekday())).date()
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


DEFINITIONS = {
    "population": "Adult accounts only (conservative birth-year rule); possible minors and unknown ages are never "
                  "recorded. Counts are distinct pseudonymous students. Cells under 5 students are suppressed.",
    "activation": "Of students who signed up in the window (and long enough ago for the period to be complete), "
                  "the share whose first checked answer came within 24 hours / 7 days of sign-up.",
    "checks_per_active_student": "For each complete ISO week (Monday to Sunday, UTC): checked answers divided by "
                                 "students with at least one checked answer that week. Mean with a normal-"
                                 "approximation 95% interval, and the median.",
    "plan_adherence": f"For each complete ISO week: of students who had set a plan before the week began, the share "
                      f"with {PLAN_ADHERENT_DAYS}+ plan days that week. A plan day is a UTC day with "
                      f"{PLAN_DAY_ANSWERS}+ checked answers while the student has a goal.",
    "retention": "By sign-up ISO week: week-1 = at least one checked answer on days 7-13 after sign-up; week-4 = on "
                 "days 28-34. A cohort is reported only once the period is complete for all its members.",
    "time_to_first_misconception": "Minutes from sign-up to the first misconception shown, for students who "
                                   "signed up in the window and have seen one (median, quartiles); plus the share "
                                   "who saw one within 7 days.",
    "conversion": "Of students who signed up in the window, the share with a fulfilled purchase (any time so far); "
                  "and of students who started a checkout, the share who completed one.",
    "funnel_students": "Distinct students whose first event of each kind fell inside the window.",
    "north_star": "Recurrence after mastery, aggregate over all students (memory.north_star(None)); its own "
                  "publishing threshold applies.",
}


def compute_metrics(store: Store, memory=None, *, weeks: int = WINDOW_WEEKS, now: datetime | None = None) -> dict:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    weeks = max(1, min(int(weeks), 56))
    window_start = _monday(now) - timedelta(weeks=weeks)
    # signups may predate the window only for the "plan set before" checks; load all rows in retention
    rows = store.all("SELECT subject, event, props, at FROM analytics_events ORDER BY at, id")
    signup: dict[str, datetime] = {}
    first: dict[tuple[str, str], datetime] = {}
    checks: dict[str, list[datetime]] = {}
    plan_set: dict[str, datetime] = {}
    plan_days: dict[str, list[datetime]] = {}
    purchased: set[str] = set()
    checkout: set[str] = set()
    for r in rows:
        try:
            t = _parse(r["at"])
        except ValueError:
            continue
        s, e = r["subject"], r["event"]
        if e == "signup":
            signup.setdefault(s, t)
        first.setdefault((s, e), t)
        if e == "answer_checked":
            checks.setdefault(s, []).append(t)
        elif e == "plan_set":
            plan_set.setdefault(s, t)
        elif e == "plan_day_done":
            plan_days.setdefault(s, []).append(t)
        elif e == "purchase" and t <= now:
            purchased.add(s)
        elif e == "checkout_started" and t >= window_start:
            checkout.add(s)

    cohort = {s: t for s, t in signup.items() if window_start <= t <= now}

    # activation
    def activated(within: timedelta) -> dict:
        eligible = [s for s, t in cohort.items() if t + within <= now]
        k = sum(1 for s in eligible if (fc := first.get((s, "answer_checked"))) and fc - cohort[s] <= within)
        return rate(k, len(eligible))

    # complete ISO weeks inside the window
    this_monday = _monday(now)
    week_starts = [this_monday - timedelta(weeks=i) for i in range(weeks, 0, -1)]

    per_week = []
    adherence = []
    for ws in week_starts:
        we = ws + timedelta(weeks=1)
        counts = [sum(1 for t in ts if ws <= t < we) for ts in checks.values()]
        active = [c for c in counts if c > 0]
        per_week.append({"week": _iso_week(ws), "starts": ws.date().isoformat(),
                         "active_students": len(active) if len(active) >= min_cell() else f"<{min_cell()}",
                         "checks_per_active_student": mean_cell([float(c) for c in active])})
        planned = [s for s, t in plan_set.items() if t < ws]
        kept = sum(1 for s in planned
                   if len({t.date() for t in plan_days.get(s, []) if ws <= t < we}) >= PLAN_ADHERENT_DAYS)
        adherence.append({"week": _iso_week(ws), "starts": ws.date().isoformat(), **rate(kept, len(planned))})

    # retention by sign-up week cohort
    cohorts: dict[str, list[str]] = {}
    for s, t in cohort.items():
        cohorts.setdefault(_iso_week(t), []).append(s)

    def active_between(s: str, start: datetime, end: datetime) -> bool:
        return any(start <= t < end for t in checks.get(s, []))

    retention = []
    for wk in sorted(cohorts):
        members = cohorts[wk]
        last_signup = max(cohort[s] for s in members)
        row: dict[str, Any] = {"cohort": wk, "students": len(members) if len(members) >= min_cell() else f"<{min_cell()}"}
        for label, d0 in (("week_1", 7), ("week_4", 28)):
            if last_signup + timedelta(days=d0 + 7) > now:
                row[label] = {"pending": True}
                continue
            k = sum(1 for s in members if active_between(s, cohort[s] + timedelta(days=d0),
                                                          cohort[s] + timedelta(days=d0 + 7)))
            row[label] = rate(k, len(members))
        retention.append(row)

    # onboarding: time to first misconception
    mins = []
    within7 = []
    for s, t in cohort.items():
        fm = first.get((s, "misconception_shown"))
        if fm is not None and fm >= t:
            mins.append((fm - t).total_seconds() / 60)
        if t + timedelta(days=7) <= now:
            within7.append(bool(fm is not None and t <= fm <= t + timedelta(days=7)))
    time_to_misc = {"minutes": median_cell(mins), "within_7_days": rate(sum(within7), len(within7))}

    # conversion
    conversion = {"signup_to_paid": rate(sum(1 for s in cohort if s in purchased), len(cohort)),
                  "checkout_to_paid": rate(sum(1 for s in checkout if s in purchased), len(checkout))}

    def distinct(event: str) -> int | str:
        n = sum(1 for (s, e), t in first.items() if e == event and window_start <= t <= now)
        return n if n >= min_cell() else f"<{min_cell()}"

    funnel = {e: distinct(e) for e in EVENTS}

    north = None
    if memory is not None:
        try:
            north = memory.north_star(None)
        except Exception:                              # noqa: BLE001 - a broken metric must not hide the rest
            north = {"error": "unavailable"}

    return {"generated_at": _fmt(now), "window": {"weeks": weeks, "from": window_start.date().isoformat(),
                                                  "to": now.date().isoformat()},
            "min_cell": min_cell(), "signups": len(cohort) if len(cohort) >= min_cell() else f"<{min_cell()}",
            "activation": {"within_24h": activated(timedelta(hours=24)), "within_7d": activated(timedelta(days=7))},
            "checks_per_active_student": per_week, "plan_adherence": adherence, "retention": retention,
            "time_to_first_misconception": time_to_misc, "conversion": conversion,
            "funnel_students": funnel, "north_star": north, "definitions": DEFINITIONS}
