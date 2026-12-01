"""In-app notifications, built on the practices consumer learning and fintech apps converge on.

  * Two kinds. Transactional (payment, pass, account) always arrives. Engagement (reminders,
    progress, nudges) respects the student's preferences, quiet hours and a daily cap.
  * Quiet hours in the student's own time zone, default 21:00-07:00 (many users are minors);
    engagement messages created then are held until the window ends.
  * At most 2 engagement messages a day; a de-duplication key stops repeats; every message has
    an expiry, so a stale "your exam is in 7 days" never shows up late.
  * Every message is actionable (a deep link) and says why it was sent.
  * Tone rules: encouraging and specific; no guilt, shame or fake urgency.
  * Channels: in-app now; `channels` is stored so email/push delivery can be added later
    without changing callers.

Events are raised by the product (payment fulfilled, mock finished, mastery reached) and a
`sweep()` evaluates time-based conditions (streak, exam countdown, review due, pass ending).
It runs when the student opens the app and can also run on a schedule.
"""

from __future__ import annotations

import json
import secrets
from datetime import date, datetime, timedelta, timezone

from prepzy_check.db import Store

SCHEMA = """
CREATE TABLE IF NOT EXISTS notifications (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, kind TEXT NOT NULL, category TEXT NOT NULL,
  priority TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, action TEXT,
  reason TEXT, dedupe TEXT, channels TEXT NOT NULL DEFAULT '["in_app"]',
  created TEXT NOT NULL, deliver_after TEXT NOT NULL, expires TEXT, read_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS notif_dedupe ON notifications(student, dedupe);
CREATE INDEX IF NOT EXISTS notif_student ON notifications(student, deliver_after);
CREATE TABLE IF NOT EXISTS notification_prefs (
  student TEXT PRIMARY KEY, reminders INTEGER NOT NULL DEFAULT 1,
  progress INTEGER NOT NULL DEFAULT 1, quiet_start INTEGER NOT NULL DEFAULT 21,
  quiet_end INTEGER NOT NULL DEFAULT 7, tz_minutes INTEGER NOT NULL DEFAULT 330,
  daily_cap INTEGER NOT NULL DEFAULT 2, snooze_until TEXT);
"""

TRANSACTIONAL = "transactional"
ENGAGEMENT = {"reminder": "reminders", "progress": "progress"}   # category -> preference


def _utc() -> datetime:
    return datetime.now(timezone.utc)


class Notifications:
    def __init__(self, store: Store) -> None:
        self.db = store
        with self.db.tx() as c:
            for statement in SCHEMA.split(";"):
                if statement.strip():
                    c.execute(statement)

    # ------------------------------------------------------------------ preferences
    def prefs(self, student: str) -> dict:
        row = self.db.one("SELECT * FROM notification_prefs WHERE student=?", (student,))
        if row is None:
            return {"reminders": True, "progress": True, "quiet_start": 21, "quiet_end": 7,
                    "tz_minutes": 330, "daily_cap": 2, "snooze_until": None}
        d = dict(row)
        d.pop("student")
        d["reminders"], d["progress"] = bool(d["reminders"]), bool(d["progress"])
        return d

    def set_prefs(self, student: str, **changes) -> dict:
        p = {**self.prefs(student), **{k: v for k, v in changes.items() if v is not None}}
        if not (0 <= p["quiet_start"] <= 23 and 0 <= p["quiet_end"] <= 23):
            raise ValueError("quiet hours are whole hours 0-23")
        if not -720 <= p["tz_minutes"] <= 840:
            raise ValueError("time zone offset out of range")
        p["daily_cap"] = max(0, min(5, int(p["daily_cap"])))
        with self.db.tx() as c:
            c.execute("INSERT INTO notification_prefs(student, reminders, progress, quiet_start,"
                      " quiet_end, tz_minutes, daily_cap, snooze_until) VALUES (?,?,?,?,?,?,?,?)"
                      " ON CONFLICT(student) DO UPDATE SET reminders=excluded.reminders, "
                      "progress=excluded.progress, quiet_start=excluded.quiet_start, quiet_end="
                      "excluded.quiet_end, tz_minutes=excluded.tz_minutes, daily_cap=excluded."
                      "daily_cap, snooze_until=excluded.snooze_until",
                      (student, int(p["reminders"]), int(p["progress"]), p["quiet_start"],
                       p["quiet_end"], p["tz_minutes"], p["daily_cap"], p["snooze_until"]))
        return self.prefs(student)

    def _quiet_until(self, p: dict, now: datetime) -> datetime | None:
        local = now + timedelta(minutes=p["tz_minutes"])
        h, qs, qe = local.hour, p["quiet_start"], p["quiet_end"]
        quiet = (qs <= h or h < qe) if qs > qe else (qs <= h < qe)
        if not quiet or qs == qe:
            return None
        end = local.replace(hour=qe, minute=0, second=0, microsecond=0)
        if end <= local:
            end += timedelta(days=1)
        return end - timedelta(minutes=p["tz_minutes"])

    # ------------------------------------------------------------------ create
    def notify(self, student: str, kind: str, category: str, title: str, body: str, *,
               action: dict | None = None, reason: str = "", dedupe: str | None = None,
               priority: str = "normal", expires_in: timedelta | None = timedelta(days=7),
               now: datetime | None = None) -> str | None:
        """Returns the notification id, or None when preferences, cap or dedupe drop it."""
        now = now or _utc()
        deliver = now
        if category != TRANSACTIONAL:
            p = self.prefs(student)
            if not p[ENGAGEMENT.get(category, "progress")]:
                return None
            if p["snooze_until"] and datetime.fromisoformat(p["snooze_until"]) > now:
                return None
            day_start = (now + timedelta(minutes=p["tz_minutes"])).replace(
                hour=0, minute=0, second=0, microsecond=0) - timedelta(minutes=p["tz_minutes"])
            sent = self.db.one("SELECT COUNT(*) n FROM notifications WHERE student=? AND "
                               "category!=? AND created>=?",
                               (student, TRANSACTIONAL, day_start.isoformat()))["n"]
            if sent >= p["daily_cap"]:
                return None
            deliver = self._quiet_until(p, now) or now
        nid = "n_" + secrets.token_hex(8)
        try:
            with self.db.tx() as c:
                c.execute("INSERT INTO notifications(id, student, kind, category, priority, "
                          "title, body, action, reason, dedupe, created, deliver_after, expires)"
                          " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (nid, student, kind, category, priority, title, body,
                           json.dumps(action) if action else None, reason, dedupe,
                           now.isoformat(), deliver.isoformat(),
                           (now + expires_in).isoformat() if expires_in else None))
        except Exception as exc:
            if "UNIQUE" in str(exc):
                return None                      # already sent: de-duplicated
            raise
        return nid

    # ------------------------------------------------------------------ read
    def inbox(self, student: str, limit: int = 30, now: datetime | None = None) -> dict:
        now = (now or _utc()).isoformat()
        rows = self.db.all("SELECT * FROM notifications WHERE student=? AND deliver_after<=? "
                           "AND (expires IS NULL OR expires>?) ORDER BY "
                           "CASE priority WHEN 'high' THEN 0 ELSE 1 END, created DESC LIMIT ?",
                           (student, now, now, max(1, min(limit, 100))))
        items = [{"id": r["id"], "kind": r["kind"], "category": r["category"],
                  "priority": r["priority"], "title": r["title"], "body": r["body"],
                  "action": json.loads(r["action"]) if r["action"] else None,
                  "reason": r["reason"], "created": r["created"], "read": bool(r["read_at"])}
                 for r in rows]
        return {"unread": sum(not i["read"] for i in items), "items": items}

    def mark_read(self, student: str, nid: str | None = None) -> int:
        with self.db.tx() as c:
            cur = c.execute("UPDATE notifications SET read_at=? WHERE student=? AND read_at IS "
                            "NULL" + (" AND id=?" if nid else ""),
                            (_utc().isoformat(), student) + ((nid,) if nid else ()))
            return cur.rowcount

    # ------------------------------------------------------------------ time-based rules
    def sweep(self, student: str, *, exam_date: str | None, cartridge: str | None,
              streak: int, practised_today: bool, review_due: list[str],
              pass_until: str | None, now: datetime | None = None) -> list[str]:
        """Evaluate time-based conditions once; dedupe keys make repeated sweeps safe."""
        now = now or _utc()
        today = now.date().isoformat()
        made: list[str] = []

        def add(*args, **kw):
            nid = self.notify(student, *args, now=now, **kw)
            if nid:
                made.append(nid)

        if exam_date:
            days = (date.fromisoformat(exam_date) - now.date()).days
            if days in (30, 14, 7, 3, 1):
                tip = {30: "a full mock this week shows where the points are",
                       14: "switch to timed sections to build pace",
                       7: "one more mock, then review your mistake notebook",
                       3: "light review of your notebook; no new topics",
                       1: "rest, check the test-day checklist, and sleep well"}[days]
                add("exam_countdown", "progress",
                    f"{days} day{'s' if days > 1 else ''} to your exam",
                    f"Suggested now: {tip}.", action={"label": "Open my plan", "route": "#home"},
                    reason="You set an exam date.", dedupe=f"countdown:{exam_date}:{days}",
                    expires_in=timedelta(days=1))
        if streak >= 2 and not practised_today:
            add("streak", "reminder", f"Keep your {streak}-day streak going",
                "Five adaptive questions take about eight minutes.",
                action={"label": "Practise 5 questions", "route": "#practice"},
                reason="You practised on each of the last days.",
                dedupe=f"streak:{today}", expires_in=timedelta(hours=18))
        if review_due:
            add("review_due", "reminder", "Time to recheck a skill you mastered",
                f"A quick check keeps {review_due[0]} fresh. Spaced review is how it sticks.",
                action={"label": "Recheck now", "route": "#mastery"},
                reason="It has been over two weeks since you practised it.",
                dedupe=f"review:{review_due[0]}:{now.isocalendar()[1]}")
        if pass_until:
            left = (datetime.fromisoformat(pass_until) - now).days
            if 0 <= left <= 3:
                add("pass_ending", TRANSACTIONAL, "Your prep pass ends soon",
                    f"It ends in {left} day{'s' if left != 1 else ''}. Nothing renews by itself.",
                    action={"label": "See passes", "route": "#plans"},
                    reason="You have an active prep pass.", dedupe=f"pass_end:{pass_until}")
        return made

    # ------------------------------------------------------------------ product events
    def payment_received(self, student: str, plan_name: str, until: str) -> None:
        self.notify(student, "payment", TRANSACTIONAL, "Payment received",
                    f"Your {plan_name} is active until {until[:10]}.",
                    action={"label": "Start practising", "route": "#practice"},
                    reason="You bought a prep pass.", priority="high", expires_in=None,
                    dedupe=f"paid:{until}")

    def pass_revoked(self, student: str, plan_name: str, reason: str, ref: str) -> None:
        self.notify(student, "payment", TRANSACTIONAL, "Your prep pass was ended",
                    f"{reason} Access from the {plan_name} was removed. Contact support if this "
                    "looks wrong.", action={"label": "See passes", "route": "#plans"},
                    reason="A refund or dispute was recorded for your payment.", priority="high",
                    expires_in=None, dedupe=f"revoked:{ref}")

    def payment_failed(self, student: str, plan_name: str, ref: str) -> None:
        self.notify(student, "payment", TRANSACTIONAL, "Your payment did not go through",
                    f"Your bank payment for the {plan_name} did not go through, so no pass was "
                    "added. You can try again, for example with a card.",
                    action={"label": "See passes", "route": "#plans"},
                    reason="Your bank reported a failed payment for a prep pass.",
                    priority="high", expires_in=timedelta(days=14), dedupe=f"failed:{ref}")

    def mock_ready(self, student: str, mock_id: str, score: dict | None) -> None:
        head = (score or {}).get("total") if score and "total" in score else score
        raw = (score or {}).get("raw")
        if raw:
            body = (f"Raw score {raw['correct']} out of {raw['of']}. Your review and fix-it plan are ready.")
        elif head and head.get("estimate") is not None:
            body = (f"Practice estimate {head['estimate']} (range {head['range'][0]}-"
                    f"{head['range'][1]}). Your review and fix-it plan are ready.")
        else:
            body = "Your review and fix-it plan are ready."
        self.notify(student, "mock_results", "progress", "Your results are ready", body,
                    action={"label": "Review results", "route": f"#results/{mock_id}"},
                    reason="You finished an exam.", priority="high",
                    dedupe=f"mock:{mock_id}", expires_in=timedelta(days=14))

    def guardian_decision(self, student: str, decision: str, ref: str) -> None:
        """decision: approved | declined | revoked. Transactional: the student must always see it."""
        text = {"approved": ("Your parent or guardian approved your account",
                             "The AI features (photo reading, AI-assisted checking and the tutor) "
                             "are now available to you.", "#home"),
                "declined": ("Your parent or guardian did not approve",
                             "The AI features stay off. Practice and mock exams still work. You can "
                             "ask again from Settings.", "#settings"),
                "revoked": ("Parent approval was withdrawn",
                            "The AI features are switched off. You can ask again from Settings.",
                            "#settings")}[decision]
        self.notify(student, "guardian", TRANSACTIONAL, text[0], text[1],
                    action={"label": "Open settings" if decision != "approved" else "Back to today",
                            "route": text[2]},
                    reason="Parent or guardian approval is required for students under 18.",
                    priority="high", expires_in=None, dedupe=f"guardian:{decision}:{ref}")

    def mastered(self, student: str, skill_name: str, skill: str) -> None:
        self.notify(student, "mastery", "progress", f"You mastered {skill_name}",
                    "We will recheck it in two weeks so it stays solid.",
                    action={"label": "See mastery", "route": "#mastery"},
                    reason="Your recent answers on this skill are consistently right.",
                    dedupe=f"mastered:{skill}", expires_in=timedelta(days=7))


# ---------------------------------------------------------------------- outbound email
class Mailer:
    """Transactional email for account safety: password reset and guardian-consent links.

    These are not engagement messages, so quiet hours, preferences and the daily cap do not apply.

    Backends (chosen from the environment, `env` is injectable for tests):
      * SMTP   when PREPZY_SMTP_HOST is set: any relay, including Amazon SES's SMTP endpoint. TLS with
               certificate verification, timeouts and retry with back-off are in mail.py (see the settings
               there and in .env.example). Delivery runs on a small worker pool so a request is never slower
               for an address that has an account (no timing hint for enumeration); `flush()` waits for it.
      * dev    otherwise, unless PREPZY_ENV=production: the message, including its link, is written to the
               `prepzy.mail.dev` log and kept in `outbox` so a developer (or a test) can open it.
      * none   production without SMTP: `send` returns False and logs only that mail is not
               configured. Links are never logged in production.
    """

    OUTBOX_MAX = 50
    WORKERS = 4

    def __init__(self, env: dict | None = None, transport=None) -> None:
        import logging
        import os
        self.env = env if env is not None else os.environ
        self.log = logging.getLogger("prepzy.mail")
        self.dev_log = logging.getLogger("prepzy.mail.dev")
        self.outbox: list[dict] = []
        self.failed = 0                      # messages that could not be delivered after retries
        self._transport = transport
        self._pool = None
        self._pending: set = set()

    @property
    def smtp(self) -> bool:
        return bool(self.env.get("PREPZY_SMTP_HOST"))

    @property
    def production(self) -> bool:
        return self.env.get("PREPZY_ENV") == "production"

    @property
    def available(self) -> bool:
        return self.smtp or not self.production

    def public_url(self) -> str:
        return self.env.get("PREPZY_PUBLIC_URL", "http://localhost:8000").rstrip("/")

    @property
    def transport(self):
        if self._transport is None:
            from prepzy_check.mail import SmtpTransport
            self._transport = SmtpTransport(self.env)
        return self._transport

    def send(self, to: str, subject: str, body: str, kind: str = "account") -> bool:
        """Queue one message. True when it was handed to a backend."""
        if self.smtp:
            if self._pool is None:
                from concurrent.futures import ThreadPoolExecutor
                self._pool = ThreadPoolExecutor(max_workers=self.WORKERS, thread_name_prefix="prepzy-mail")
            future = self._pool.submit(self._deliver, to, subject, body, kind)
            self._pending.add(future)
            future.add_done_callback(self._pending.discard)
            return True
        if self.production:
            self.log.error("mail not configured (set PREPZY_SMTP_HOST): %s message dropped", kind)
            return False
        self.outbox.append({"to": to, "subject": subject, "body": body, "kind": kind})
        del self.outbox[:-self.OUTBOX_MAX]
        self.dev_log.info("DEV MAIL to=%s subject=%s\n%s", to, subject, body)
        return True

    def last(self, to: str | None = None, kind: str | None = None) -> dict | None:
        for m in reversed(self.outbox):
            if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind):
                return m
        return None

    def _deliver(self, to: str, subject: str, body: str, kind: str) -> bool:
        from prepzy_check.mail import MailError
        try:
            self.transport.deliver(to, subject, body, kind)
            return True
        except MailError:                                    # already logged, without the address
            self.failed += 1
        except Exception as exc:                             # delivery is best-effort; never raise into a request
            self.failed += 1
            self.log.error("mail delivery crashed: %s", type(exc).__name__)
        return False

    def flush(self, timeout: float = 30.0) -> bool:
        """Wait for queued messages (tests, shutdown). True when none is left."""
        from concurrent.futures import wait
        pending = list(self._pending)
        done, not_done = wait(pending, timeout=timeout)
        return not not_done

    def close(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=False)
            self._pool = None
