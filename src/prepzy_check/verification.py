"""Email verification and an enumeration-proof sign-up (v0.15).

Until v0.14 `POST /v1/auth/signup` answered "an account with this email exists" for a
registered address, so anyone could test whether a given person studies with Prepzy, and no
address was ever confirmed. v0.15 adds two sign-up modes:

  verify   (PREPZY_SIGNUP_MODE=verify)
           Sign-up never creates an account and never says whether the address is registered.
           The reply is always 202 "check your email". A new address receives a link; spending
           it (POST /v1/auth/verify-email) creates the account, marks the address verified and
           signs the student in. A registered address instead receives "someone tried to sign
           up with your email: sign in or reset your password". The password is hashed before
           it is stored with the pending sign-up, which expires after PENDING_HOURS.
  instant  (the default): the account is created and signed in at once; a confirmation link is emailed in
           the background and can be requested again from Settings (POST /v1/auth/verify-email/resend).

Tokens are 256-bit random values; only their SHA-256 is stored. A link works once.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import time
from datetime import date
from typing import Any

from prepzy_check import consent
from prepzy_check.accounts import EMAIL, AuthError, _hash
from prepzy_check.db import Store

PENDING_HOURS = 24
SIGNUP_ATTEMPTS_PER_EMAIL_PER_HOUR = 3
SCHEMA = ("CREATE TABLE IF NOT EXISTS email_verifications (token_hash TEXT PRIMARY KEY, student TEXT, "
          "email TEXT NOT NULL, payload TEXT, kind TEXT NOT NULL, expires INTEGER NOT NULL, used INTEGER "
          "NOT NULL DEFAULT 0)")
CHECK_EMAIL = {"status": "check_email",
               "message": "Check your inbox. If this address can be used for a new account, we've sent a "
                          f"link to finish signing up; it works for {PENDING_HOURS} hours. If you already "
                          "have an account, the email explains how to sign in."}


class LinkInvalid(ValueError):
    pass


def mode(env: dict | None = None) -> str:
    """`instant` by default everywhere (product decision, Dec 2026): the account is created and signed in at
    once and a confirmation link is emailed in the background, so nobody waits on their inbox to start.
    PREPZY_SIGNUP_MODE=verify restores the email-first, enumeration-proof sign-up."""
    env = env if env is not None else os.environ
    m = env.get("PREPZY_SIGNUP_MODE")
    if m in {"verify", "instant"}:
        return m
    return "instant"


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Verification:
    def __init__(self, store: Store, accounts) -> None:
        self.db, self.accounts = store, accounts
        with self.db.tx() as c:
            c.execute(SCHEMA)
            cols = {r[1] for r in c.execute("PRAGMA table_info(accounts)")}
            if "email_verified_at" not in cols:
                c.execute("ALTER TABLE accounts ADD COLUMN email_verified_at TEXT")

    # ------------------------------------------------------------ verify-first sign-up
    def start_signup(self, *, email: str, password: str, name: str = "", country: str = "",
                     exam: str = "", exam_date: str | None = None, birth_year: int | None = None,
                     guardian_email: str | None = None) -> tuple[str, str | None]:
        """Validate like a normal sign-up and return ('new', token) or ('exists', None). The
        caller replies identically in both cases and emails the address."""
        email = email.strip().lower()
        if not EMAIL.match(email):
            raise AuthError("enter a valid email address")
        if len(password) < 8:
            raise AuthError("use a password of at least 8 characters")
        minor = consent.possibly_minor(birth_year)
        if minor and not (guardian_email and EMAIL.match(guardian_email)):
            raise AuthError("students under 18 need a parent or guardian email")
        if exam_date:
            date.fromisoformat(exam_date)
        # Hash BEFORE looking the address up. The scrypt work (about 30 ms) used to happen only for a
        # new address, so a registered address answered about 30 ms faster and the "identical" 202
        # reply could be told apart by timing. Both outcomes now do the same work.
        pw_hash = _hash(password)
        if self.db.one("SELECT 1 FROM accounts WHERE email=?", (email,)):
            return "exists", None
        token = secrets.token_urlsafe(32)
        payload = {"pw_hash": pw_hash, "name": name[:80], "country": country[:2].upper(),
                   "exam": exam[:40], "exam_date": exam_date, "birth_year": birth_year,
                   "guardian_email": guardian_email}
        with self.db.tx() as c:
            c.execute("INSERT INTO email_verifications(token_hash, student, email, payload, kind, expires) "
                      "VALUES (?,?,?,?,?,?)", (_h(token), None, email, json.dumps(payload), "signup",
                                               int(time.time()) + PENDING_HOURS * 3600))
        return "new", token

    def finish_signup(self, token: str) -> dict[str, Any]:
        row = self._take(token, "signup")
        email = row["email"]
        p = json.loads(row["payload"])
        student = "s_" + secrets.token_hex(8)
        try:
            with self.db.tx() as c:
                c.execute("INSERT INTO accounts(id, email, pw_hash, name, country, exam, exam_date, guardian_email, "
                          "birth_year, email_verified_at) VALUES (?,?,?,?,?,?,?,?,?,datetime('now'))",
                          (student, email, p["pw_hash"], p["name"], p["country"], p["exam"], p["exam_date"],
                           p["guardian_email"], p["birth_year"]))
                c.execute("DELETE FROM email_verifications WHERE email=? AND kind='signup'", (email,))
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise LinkInvalid("this link has already been used: sign in instead") from exc
            raise
        minor = consent.possibly_minor(p["birth_year"])
        return {"student_id": student, **self.accounts.issue_session(student), "consent_required": bool(minor),
                "email_verified": True}

    # ------------------------------------------------------------ verify an existing account
    def start_verify(self, student: str) -> tuple[str, str] | None:
        row = self.db.one("SELECT email, email_verified_at FROM accounts WHERE id=?", (student,))
        if row is None or row["email_verified_at"]:
            return None
        token = secrets.token_urlsafe(32)
        with self.db.tx() as c:
            c.execute("DELETE FROM email_verifications WHERE student=? AND kind='verify'", (student,))
            c.execute("INSERT INTO email_verifications(token_hash, student, email, kind, expires) VALUES (?,?,?,?,?)",
                      (_h(token), student, row["email"], "verify", int(time.time()) + PENDING_HOURS * 3600))
        return row["email"], token

    def finish_verify(self, token: str) -> str:
        row = self._take(token, "verify")
        with self.db.tx() as c:
            n = c.execute("UPDATE accounts SET email_verified_at=datetime('now') WHERE id=? AND email=?",
                          (row["student"], row["email"])).rowcount
        if not n:
            raise LinkInvalid("this link no longer matches an account")
        return row["student"]

    def verified(self, student: str) -> bool:
        row = self.db.one("SELECT email_verified_at FROM accounts WHERE id=?", (student,))
        return bool(row and row["email_verified_at"])

    def _take(self, token: str, kind: str):
        if not isinstance(token, str) or not 20 <= len(token) <= 100:
            raise LinkInvalid("this link is not valid")
        with self.db.tx() as c:
            row = c.execute("SELECT * FROM email_verifications WHERE token_hash=? AND kind=?",
                            (_h(token), kind)).fetchone()
            if row is None or row["used"]:
                raise LinkInvalid("this link is not valid or has already been used")
            if row["expires"] < time.time():
                raise LinkInvalid("this link has expired: sign up again to get a new one")
            c.execute("UPDATE email_verifications SET used=1 WHERE token_hash=?", (_h(token),))
        return row
