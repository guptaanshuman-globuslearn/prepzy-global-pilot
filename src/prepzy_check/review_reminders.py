"""Daily "reviews due" email (release checklist B4, 1 Dec 2026).

Delayed reviews come due about three days after a fix (learning.REVIEW_DELAY). In-app reminders only reach a
student who opens the app, so without an email the pilot's delayed-review number would measure the student's
memory, not the product. Once a day (scripts/daily_jobs.py) each eligible student with at least one remediation
step due NOW gets ONE short email: "You have N reviews due (about M minutes)" and a link to the home screen.

What counts as due (read from the learning ledger's `mistakes` projection, never inferred):
  * a delayed review: state `review_due` and its `review_due` time has passed;
  * a transfer check: state `provisionally_mastered` (available as soon as the review is passed);
  * a retention check after mastery (learning.RETENTION_DAYS): its day has passed and it is not yet done.
Records with evidence `unclassified` are left out, as the app's own next step (Learning.next_action) leaves them out.

Who gets it (every rule fails closed):
  * the account exists (erasure deletes the account at once, so an erased student is never emailed) and its email
    address is verified;
  * the preference is on. Default: ON for adults, OFF for a possible minor or an unknown age. The adult test is
    the wider band the AI and marketing-email gates use (consent.external_processing_status without a guardian:
    born so that the conservative age is over 18). Any student may switch it on or off (PUT /v1/me/review-reminders);
    a guardian's AI approval does not switch it on;
  * in-app reminders are not switched off (notification_prefs.reminders) and not snoozed;
  * not already emailed this UTC calendar day (`review_reminders.last_sent_day`). The day is claimed in one
    conditional UPDATE before sending, so a rerun or a second scheduler copy sends nothing; a failed send gives
    the claim back.
The email makes no score promise. Every email carries a signed one-click stop link and names the Settings switch.
`PREPZY_REVIEW_REMINDER_EMAIL=0` turns the job off for everyone.

Table `review_reminders` (migration 0036): student data, erasure.py DELETE, kept while the account lives.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check import consent
from prepzy_check.db import Store
from prepzy_check.learning import RETENTION_DAYS

SCHEMA = ("CREATE TABLE IF NOT EXISTS review_reminders (student TEXT PRIMARY KEY, email INTEGER, "
          "last_sent_day TEXT, updated TEXT NOT NULL DEFAULT (datetime('now')))")
KIND = "review_reminder"
MINUTES_PER_REVIEW = 2          # one fresh question each; shown as "about M minutes", never as a promise
TOKEN_PREFIX = "rr1"


def _t(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def adult(birth_year: int | None, today_year: int | None = None) -> bool:
    """True only when the birth year shows an adult on the conservative reading (the AI/marketing band)."""
    return consent.external_processing_status(birth_year, None, today_year) == consent.ALLOWED


class ReviewReminders:
    def __init__(self, store: Store, secret: bytes = b"") -> None:
        self.db, self._secret = store, secret
        with store.tx() as c:
            c.execute(SCHEMA)

    # ------------------------------------------------------------------ preference
    def pref(self, student: str) -> dict[str, Any]:
        acc = self.db.one("SELECT birth_year FROM accounts WHERE id=?", (student,))
        row = self.db.one("SELECT email, last_sent_day FROM review_reminders WHERE student=?", (student,))
        default = adult(acc["birth_year"]) if acc else False
        chosen = row["email"] if row else None
        return {"review_reminder_email": bool(default if chosen is None else chosen),
                "default": default, "chosen": chosen is not None,
                "last_sent_day": row["last_sent_day"] if row else None,
                "note": ("One short email on a day when reviews are due. On by default for adults; off by "
                         "default if you may be under 18 or have not given your birth year.")}

    def set_pref(self, student: str, on: bool) -> dict[str, Any]:
        with self.db.tx() as c:
            c.execute("INSERT INTO review_reminders(student, email) VALUES (?,?) ON CONFLICT(student) DO "
                      "UPDATE SET email=excluded.email, updated=datetime('now')", (student, int(bool(on))))
        return self.pref(student)

    def unsubscribe_token(self, student: str) -> str:
        mac = hmac.new(self._secret, f"review|{student}".encode(), hashlib.sha256).hexdigest()[:32]
        return f"{TOKEN_PREFIX}.{student}.{mac}"

    def unsubscribe(self, token: str) -> bool:
        parts = (token or "").split(".")
        if len(parts) != 3 or parts[0] != TOKEN_PREFIX or not self._secret:
            return False
        if not hmac.compare_digest(self.unsubscribe_token(parts[1]).encode(), token.encode()):
            return False
        if self.db.one("SELECT id FROM accounts WHERE id=?", (parts[1],)) is None:
            return True                               # same answer either way: no account oracle
        self.set_pref(parts[1], False)
        return True

    # ------------------------------------------------------------------ what is due
    def due(self, student: str, now: datetime | None = None) -> dict[str, int]:
        now = now or datetime.now(timezone.utc)
        out = {"review": 0, "transfer": 0, "retention": 0}
        for row in self.db.all("SELECT id, state, review_due, mastered_at FROM mistakes WHERE student=? AND "
                               "evidence<>'unclassified' AND state IN ('review_due','provisionally_mastered',"
                               "'mastered')", (student,)):
            if row["state"] == "review_due":
                due = _t(row["review_due"])
                if due is not None and due <= now:
                    out["review"] += 1
            elif row["state"] == "provisionally_mastered":
                out["transfer"] += 1
            elif row["mastered_at"]:
                done = self.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND kind="
                                   "'attempt:remediation:retention' AND correct=1 AND independent=1 AND at >= ?",
                                   (row["id"], row["mastered_at"]))["n"]
                since = _t(row["mastered_at"])
                if since is not None and done < len(RETENTION_DAYS) and \
                        now >= since + timedelta(days=RETENTION_DAYS[done]):
                    out["retention"] += 1
        out["total"] = out["review"] + out["transfer"] + out["retention"]
        return out

    # ------------------------------------------------------------------ the email
    @staticmethod
    def subject(n: int) -> str:
        return f"You have {n} review{'s' if n != 1 else ''} due (about {n * MINUTES_PER_REVIEW} minutes)"

    def email_body(self, student: str, name: str | None, n: int, public_url: str) -> str:
        first = (name or "").split()[0] if (name or "").split() else ""
        return "\n".join([
            f"Hi {first}," if first else "Hi,", "",
            f"You have {n} review{'s' if n != 1 else ''} due in Prepzy (about {n * MINUTES_PER_REVIEW} minutes).",
            "Each one is a fresh question that checks whether a mistake you fixed has stayed fixed.", "",
            f"Open Prepzy: {public_url}/#home", "",
            f"Stop these emails: {public_url}/v1/reminders/review/unsubscribe?token={self.unsubscribe_token(student)}",
            "You can also turn off review reminder emails in Settings.",
        ])

    def send_due(self, mailer, notes=None, public_url: str = "", now: datetime | None = None) -> dict[str, int]:
        """Email every eligible student with reviews due now, at most once per UTC day. Safe to run twice.
        Returns counts only (no addresses are logged)."""
        now = now or datetime.now(timezone.utc)
        day = now.astimezone(timezone.utc).date().isoformat()
        sent = skipped = 0
        rows = self.db.all("SELECT a.id, a.email, a.name, a.birth_year, r.email AS pref, r.last_sent_day "
                           "FROM accounts a LEFT JOIN review_reminders r ON r.student=a.id "
                           "WHERE a.email_verified_at IS NOT NULL AND (r.last_sent_day IS NULL OR r.last_sent_day<>?)",
                           (day,))
        for row in rows:
            s = row["id"]
            on = adult(row["birth_year"], now.year) if row["pref"] is None else bool(row["pref"])
            if not on:
                skipped += 1
                continue
            if notes is not None:
                p = notes.prefs(s)
                snooze = _t(p.get("snooze_until"))
                if not p["reminders"] or (snooze is not None and snooze > now):
                    skipped += 1
                    continue
            n = self.due(s, now)["total"]
            if n == 0:
                skipped += 1
                continue
            # Claim the day BEFORE sending: of any number of runners, exactly one gets rowcount 1. The account must
            # still exist and the preference must not have been switched off meanwhile.
            with self.db.tx() as c:
                c.execute("INSERT INTO review_reminders(student) SELECT id FROM accounts WHERE id=? "
                          "ON CONFLICT(student) DO NOTHING", (s,))
                prev = c.execute("SELECT last_sent_day FROM review_reminders WHERE student=?", (s,)).fetchone()
                claimed = c.execute("UPDATE review_reminders SET last_sent_day=? WHERE student=? AND "
                                    "(last_sent_day IS NULL OR last_sent_day<>?) AND (email IS NULL OR email=1)",
                                    (day, s, day)).rowcount
            if not claimed:
                skipped += 1
                continue
            ok = False
            try:
                ok = mailer.send(row["email"], self.subject(n), self.email_body(s, row["name"], n, public_url),
                                 kind=KIND)
            finally:
                if not ok:
                    with self.db.tx() as c:
                        c.execute("UPDATE review_reminders SET last_sent_day=? WHERE student=? AND last_sent_day=?",
                                  (prev["last_sent_day"] if prev else None, s, day))
            if ok:
                sent += 1
            else:
                skipped += 1
        return {"sent": sent, "skipped": skipped}


def enabled(env=None) -> bool:
    import os
    env = os.environ if env is None else env
    return (env.get("PREPZY_REVIEW_REMINDER_EMAIL") or "1").strip().lower() not in {"0", "false", "no", "off"}


def main() -> int:
    """`python -m prepzy_check.review_reminders`: send today's review-due emails (run daily by the scheduler)."""
    import os

    from prepzy_check.notifications import Mailer, Notifications
    if not enabled():
        print("review reminder email: off (PREPZY_REVIEW_REMINDER_EMAIL=0)")
        return 0
    secret = os.environ.get("PREPZY_AUTH_SECRET", "").encode()
    if len(secret) < 16:
        print("PREPZY_AUTH_SECRET (16+ chars) is required so stop links can be verified")
        return 2
    store = Store()
    mailer = Mailer()
    out = ReviewReminders(store, secret).send_due(mailer, Notifications(store), mailer.public_url())
    mailer.flush()
    print(f"review reminder email: sent={out['sent']} skipped={out['skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
