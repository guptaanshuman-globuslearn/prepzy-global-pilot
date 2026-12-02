"""In-app ratings and student reviews (1 Dec 2026, owner request; migration 0037).

Student side: "How helpful was this?" (1 to 5 stars) with an optional comment (at most COMMENT_MAX characters), shown
after a fix or twin success and as a light end-of-session prompt. It is skippable and asked at most once per UTC day
per student: a submit or a skip claims the day (one row per student per day, a UNIQUE index), so a second prompt that
day gets 409. The app never shows it during a timed test (web/app.html checks that no timed section is open).

Consent to quote: a separate opt-in, "You can quote my comment on the Prepzy website (first name and exam only)". Off
by default. Refused (403) for a possible minor or an unknown age, on the same conservative adult reading the AI and
marketing gates use (review_reminders.adult). Withdrawing it clears every site approval of that student's comments.
Nothing is shown on the public site yet; the Owner can only mark comments "approved for site" in the CMS.

Staff (cms_ratings_routes.py): averages with n and a 95% interval per exam and screen (adults only, groups under
analytics.min_cell() hidden), recent comments (support.lookup, every view audited), and consented comments with an
Approve-for-site toggle (ratings.approve: Owner only, audited).

Tables `feedback_ratings` and `feedback_publish_consent`: student data, erasure.py DELETE, in the export. Ratings are
deleted after retention.FEEDBACK_RATING_DAYS; the consent row is kept while the account lives.
"""
from __future__ import annotations

import math
import re
import secrets
from datetime import datetime, timezone
from typing import Any

from prepzy_check.db import Store
from prepzy_check.review_reminders import adult

SCREENS = ("fix_success", "twin_success", "session_end")
COMMENT_MAX = 500
CALLS_PER_HOUR = 20               # rating, skip and consent changes together, per student (accounts.auth_throttle)
_EXAM = re.compile(r"[a-z0-9_]{1,40}")
_MODE = re.compile(r"[a-z_]{1,24}")


class RatingError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def today(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime("%Y-%m-%d")


def first_name(name: str | None) -> str:
    parts = str(name or "").split()
    return parts[0][:40] if parts else ""


def mean_interval(values: list[int]) -> tuple[float, float, float]:
    """Mean and a normal-approximation 95% interval (t is not needed at the sizes shown), clamped to 1..5."""
    n = len(values)
    m = sum(values) / n
    if n < 2:
        return m, 1.0, 5.0
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1))
    half = 1.96 * sd / math.sqrt(n)
    return m, max(1.0, m - half), min(5.0, m + half)


class Ratings:
    def __init__(self, store: Store) -> None:
        self.db = store

    def _adult(self, student: str) -> bool:
        acc = self.db.one("SELECT birth_year FROM accounts WHERE id=?", (student,))
        return bool(acc) and adult(acc["birth_year"])

    def consent(self, student: str) -> bool:
        row = self.db.one("SELECT consent FROM feedback_publish_consent WHERE student=?", (student,))
        return bool(row and row["consent"]) and self._adult(student)

    # ------------------------------------------------------------------ student
    def status(self, student: str, now: datetime | None = None) -> dict[str, Any]:
        asked = self.db.one("SELECT 1 FROM feedback_ratings WHERE student=? AND day=?", (student, today(now)))
        can = self._adult(student)
        return {"ask_today": asked is None, "can_offer_publish": can, "publish_consent": self.consent(student),
                "comment_max": COMMENT_MAX}

    def submit(self, student: str, body: dict, now: datetime | None = None) -> dict[str, Any]:
        body = body or {}
        screen = str(body.get("screen") or "")
        if screen not in SCREENS:
            raise RatingError(422, "invalid_input", "screen must be one of " + ", ".join(SCREENS))
        skipped = bool(body.get("skipped"))
        rating = body.get("rating")
        if skipped:
            rating, comment = None, ""
        else:
            if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
                raise RatingError(422, "invalid_input", "rating must be a whole number from 1 to 5")
            raw = str(body.get("comment") or "").strip()
            if len(raw) > COMMENT_MAX:
                raise RatingError(422, "invalid_input", f"the comment can be at most {COMMENT_MAX} characters")
            comment = raw
        exam = str(body.get("exam") or "").strip().lower()
        mode = str(body.get("input_mode") or "").strip().lower()
        exam = exam if _EXAM.fullmatch(exam) else None
        mode = mode if _MODE.fullmatch(mode) else None
        want_publish = bool(body.get("publish_ok")) and not skipped
        if want_publish and not self._adult(student):
            raise RatingError(403, "forbidden",
                              "Comments from students who may be under 18, or who have not given a birth year, are "
                              "never quoted on the website.")
        day = today(now)
        with self.db.tx() as c:
            if c.execute("SELECT 1 FROM feedback_ratings WHERE student=? AND day=?", (student, day)).fetchone():
                raise RatingError(409, "conflict", "You have already been asked today. Thank you.")
            c.execute("INSERT INTO feedback_ratings(id, student, day, rating, comment, screen, exam, input_mode) "
                      "VALUES (?,?,?,?,?,?,?,?)", ("fr_" + secrets.token_urlsafe(10), student, day, rating, comment,
                                                   screen, exam, mode))
        if want_publish:
            self.set_consent(student, True)
        return {"saved": True, "skipped": skipped, "publish_consent": self.consent(student),
                "message": "" if skipped else "Thank you. This helps us make Prepzy better."}

    def set_consent(self, student: str, on: bool) -> dict[str, Any]:
        if on and not self._adult(student):
            raise RatingError(403, "forbidden",
                              "Comments from students who may be under 18, or who have not given a birth year, are "
                              "never quoted on the website.")
        with self.db.tx() as c:
            c.execute("INSERT INTO feedback_publish_consent(student, consent) VALUES (?,?) ON CONFLICT(student) DO "
                      "UPDATE SET consent=excluded.consent, updated=datetime('now')", (student, int(bool(on))))
            if not on:
                c.execute("UPDATE feedback_ratings SET site_approved=0, approved_by=NULL, approved_at=NULL "
                          "WHERE student=?", (student,))
        return self.consent_view(student)

    def consent_view(self, student: str) -> dict[str, Any]:
        return {"publish_consent": self.consent(student), "can_offer_publish": self._adult(student),
                "note": ("If you say yes, Prepzy may quote your comment on its website with your first name and exam "
                         "only. Off by default, and never for students who may be under 18. You can turn it off at "
                         "any time; quoted comments are then taken down.")}

    # ------------------------------------------------------------------ staff
    def summary(self, since: str, adults: set[str], min_cell: int) -> list[dict[str, Any]]:
        groups: dict[tuple[str, str], list[tuple[str, int]]] = {}
        for r in self.db.all("SELECT student, exam, screen, rating FROM feedback_ratings WHERE rating IS NOT NULL "
                             "AND created >= ?", (since,)):
            if r["student"] in adults:
                groups.setdefault((r["exam"] or "unknown", r["screen"]), []).append((r["student"], int(r["rating"])))
        out = []
        for (exam, screen), rows in sorted(groups.items()):
            students = len({s for s, _ in rows})
            if students < min_cell:
                out.append({"exam": exam, "screen": screen, "suppressed": True, "students": f"<{min_cell}"})
                continue
            m, lo, hi = mean_interval([v for _, v in rows])
            out.append({"exam": exam, "screen": screen, "n": len(rows), "students": students, "mean": round(m, 2),
                        "interval": [round(lo, 2), round(hi, 2)]})
        return out

    def comments(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.db.all("SELECT f.id, f.created, f.rating, f.comment, f.screen, f.exam, f.input_mode, a.email "
                           "FROM feedback_ratings f LEFT JOIN accounts a ON a.id=f.student WHERE f.comment != '' "
                           "ORDER BY f.created DESC LIMIT ?", (limit,))
        return [dict(x) for x in rows]

    def publishable(self) -> list[dict[str, Any]]:
        rows = self.db.all("SELECT f.id, f.student, f.created, f.rating, f.comment, f.exam, f.site_approved, "
                           "f.approved_at, a.name, a.birth_year FROM feedback_ratings f JOIN feedback_publish_consent p "
                           "ON p.student=f.student AND p.consent=1 JOIN accounts a ON a.id=f.student "
                           "WHERE f.comment != '' ORDER BY f.created DESC LIMIT 300")
        return [{"id": r["id"], "created": r["created"], "rating": r["rating"], "comment": r["comment"],
                 "exam": r["exam"], "first_name": first_name(r["name"]), "approved": bool(r["site_approved"]),
                 "approved_at": r["approved_at"]}
                for r in rows if adult(r["birth_year"])]

    def approve(self, rid: str, on: bool, staff_id: str) -> dict[str, Any]:
        row = self.db.one("SELECT student, comment FROM feedback_ratings WHERE id=?", (rid,))
        if row is None:
            raise RatingError(404, "not_found", "no such rating")
        if on and (not row["comment"] or not self.consent(row["student"])):
            raise RatingError(409, "conflict", "this student has not agreed to be quoted (or the comment is empty)")
        with self.db.tx() as c:
            if on:
                c.execute("UPDATE feedback_ratings SET site_approved=1, approved_by=?, approved_at=datetime('now') "
                          "WHERE id=?", (staff_id, rid))
            else:
                c.execute("UPDATE feedback_ratings SET site_approved=0, approved_by=NULL, approved_at=NULL WHERE id=?",
                          (rid,))
        return {"id": rid, "approved": bool(on)}
