"""Keeping handwritten solution images for 12 months, with consent (owner decision D45, 2 Dec 2026; migration 0039).

The pilot keeps a student's handwritten pages beyond the ordinary 30 days ONLY with a separate, explicit opt-in:

  * never pre-ticked; off unless the student turns it on (no row = no);
  * offered to adults only: a student who may be under 18 on the conservative birth-year reading, or who has not given
    a birth year, is never offered it, a request to turn it on is refused (403), and none of their images is retained;
  * every choice is stored (table `handwriting_image_optin`) with the time and the text version shown;
  * an upload made while the opt-in is on is marked (`tx_submissions.keep_images = 1`) and its images (the photos, PDF
    pages, ink renders and the raw pen strokes) are kept RETAIN_DAYS from upload; everything else keeps the ordinary
    retention.TRANSCRIPTION_DEFAULT_DAYS;
  * withdrawing clears the mark on every upload, so the next purge run (every 10 minutes, and the daily job) deletes
    every retained upload older than the ordinary 30 days; newer uploads follow the ordinary 30-day rule;
  * account erasure deletes everything, as for every other student table.

Staff read the retained images only through the Owner-only CMS export (cms_handwriting_routes.py), which writes a ZIP
with a pseudonymous manifest and no name or email, and audits every export.
"""

from __future__ import annotations

from typing import Any

from prepzy_check.db import Store
from prepzy_check.review_reminders import adult

TEXT_VERSION = "handwriting-images-2026-12-v2"     # v2: says exactly when withdrawn pages are deleted
TEXT = ("Keep my handwritten pages for 12 months to help improve Prepzy's handwriting reading. You can withdraw any "
        "time: kept pages older than 30 days are then deleted, and newer pages within 30 days of upload, as for "
        "everyone.")
METHODS = ("review_screen", "settings")
NOT_OFFERED = ("Keeping handwritten pages is offered only to students who are 18 or over. Your pages are deleted "
               "after 30 days.")


class OptInError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _table(db: Store) -> bool:
    return db.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='handwriting_image_optin'") is not None


def offered(db: Store, student: str) -> bool:
    """Adults only (the conservative AI band): possible minors and unknown ages never see the choice."""
    acc = db.one("SELECT birth_year FROM accounts WHERE id=?", (student,))
    return bool(acc) and adult(acc["birth_year"])


def latest(db: Store, student: str):
    if not _table(db):
        return None
    return db.one("SELECT accepted, text_version, method, at FROM handwriting_image_optin WHERE student=? "
                  "ORDER BY id DESC LIMIT 1", (student,))


def active(db: Store, student: str) -> bool:
    """True when the student's latest choice is yes, they are an adult now, and they were an adult when they said yes
    (a birth year corrected later never turns an earlier yes into consent from a possible minor)."""
    row = latest(db, student)
    if not row or not row["accepted"] or not offered(db, student):
        return False
    acc = db.one("SELECT birth_year FROM accounts WHERE id=?", (student,))
    return adult(acc["birth_year"], int(str(row["at"])[:4]))


def active_students(db: Store) -> set[str]:
    if not _table(db):
        return set()
    last: dict[str, int] = {}
    for r in db.all("SELECT student, accepted FROM handwriting_image_optin ORDER BY id"):
        last[r["student"]] = int(r["accepted"])
    return {s for s, a in last.items() if a and active(db, s)}


def status(db: Store, student: str) -> dict[str, Any]:
    from prepzy_check import retention
    can = offered(db, student)
    row = latest(db, student)
    return {"offered": can, "opted_in": active(db, student), "decided": row is not None,
            "text": TEXT if can else "", "text_version": TEXT_VERSION,
            "keep_days": retention.HANDWRITING_OPTIN_DAYS, "default_days": retention.transcription_days(),
            "note": ("" if can else NOT_OFFERED)}


def set_choice(db: Store, student: str, on: bool, method: str = "settings") -> dict[str, Any]:
    if method not in METHODS:
        method = "settings"
    if on and not offered(db, student):
        raise OptInError(403, "forbidden", NOT_OFFERED)
    row = latest(db, student)
    with db.tx() as c:
        if not (row and bool(row["accepted"]) == bool(on) and row["text_version"] == TEXT_VERSION):
            c.execute("INSERT INTO handwriting_image_optin(student, accepted, text_version, method) VALUES (?,?,?,?)",
                      (student, int(bool(on)), TEXT_VERSION, method))
        if not on:            # withdrawal: no upload is kept past the ordinary 30 days from now on
            c.execute("UPDATE tx_submissions SET keep_images=0 WHERE student=? AND keep_images=1", (student,))
    return status(db, student)
