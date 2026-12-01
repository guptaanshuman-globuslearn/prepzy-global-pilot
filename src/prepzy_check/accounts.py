"""Student accounts for the standalone app: sign-up, sign-in, signed expiring tokens.

Passwords: scrypt (memory-hard), per-user salt, constant-time comparison (also for unknown
emails, so timing does not reveal which emails have accounts).

Tokens (v0.13 lifecycle):
  access   `<student>.<exp>.<token_version>.<sid>.<hmac>`, signed with PREPZY_AUTH_SECRET,
           valid ACCESS_TOKEN_SECONDS. Every request also checks the database: the session
           `sid` must exist, be unexpired and not revoked, and `token_version` must equal the
           account's current one. So logout and password change take effect immediately.
  refresh  opaque random, stored only as a SHA-256 hash, valid REFRESH_TOKEN_DAYS, ROTATED on
           every use. Presenting an already-used refresh token means it was copied: the whole
           session is revoked (theft detection).
  Sessions have an absolute lifetime of SESSION_MAX_DAYS however often they are refreshed.
Old 3-part tokens from before this change are rejected (fail closed): clients sign in again.

Rate limiting is stored in the database (survives restarts, shared by workers); see
`blocked()` / `record_failure()`. Under-18s: the account records a guardian email and
`consent_required` until the guardian confirms (COPPA in the US under 13; India's DPDP Act
under 18).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import time
from datetime import date

from prepzy_check import consent
from prepzy_check.db import Store

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}$")
ACCESS_TOKEN_SECONDS = 3600            # short: the client refreshes silently
REFRESH_TOKEN_DAYS = 30                # sliding, rotated on use
SESSION_MAX_DAYS = 90                  # absolute cap, regardless of refreshes
LOGIN_FAILS_PER_EMAIL = 5              # per LOGIN_WINDOW_SECONDS
LOGIN_FAILS_PER_IP = 30
LOGIN_WINDOW_SECONDS = 900
SIGNUPS_PER_IP_PER_HOUR = 20
RESET_LINK_MINUTES = 30                # password-reset link lifetime
RESETS_PER_EMAIL_PER_HOUR = 3          # more are answered the same way but send nothing
RESETS_PER_IP_PER_HOUR = 10


UNUSABLE_HASH = "!sso"                 # pw_hash of an SSO-only account: never verifies


class AuthError(Exception):
    pass


class Throttled(AuthError):
    """Too many attempts; routes answer 429."""


class ResetLinkInvalid(AuthError):
    """The reset link is unknown, expired, already used, tampered with, or was issued before the
    password last changed. One error for all of them so a caller learns nothing about which."""


def _hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${base64.b64encode(salt).decode()}${base64.b64encode(key).decode()}"


def _verify(password: str, stored: str) -> bool:
    try:
        _, salt, _ = stored.split("$")
        return hmac.compare_digest(_hash(password, base64.b64decode(salt)).encode(),
                                   stored.encode())
    except (ValueError, TypeError):
        return False


_DUMMY_HASH: str | None = None


def _burn_time(password: str) -> None:
    """Spend the same scrypt work as a real check, so unknown emails are not detectably faster."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = _hash("dummy-password-for-timing")
    _verify(password, _DUMMY_HASH)


def _key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


class Accounts:
    def __init__(self, store: Store, secret: bytes) -> None:
        if len(secret) < 16:
            raise ValueError("PREPZY_AUTH_SECRET must be at least 16 bytes")
        self.db, self._secret = store, secret

    def _mac(self, body: str) -> str:
        return hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()

    def _access(self, student: str, sid: str, tv: int, now: int | None = None) -> str:
        body = f"{student}.{(now or int(time.time())) + ACCESS_TOKEN_SECONDS}.{tv}.{sid}"
        return f"{body}.{self._mac(body)}"

    def issue_session(self, student: str) -> dict:
        """Start a new signed-in session (one per device) and return its tokens."""
        now = int(time.time())
        sid = secrets.token_hex(12)
        row = self.db.one("SELECT token_version FROM accounts WHERE id=?", (student,))
        tv = int(row["token_version"]) if row else 0
        with self.db.tx() as c:
            c.execute("INSERT INTO auth_sessions(sid, student, created, expires) VALUES (?,?,?,?)",
                      (sid, student, now, now + SESSION_MAX_DAYS * 86400))
            refresh = self._new_refresh(c, student, sid, now, now + SESSION_MAX_DAYS * 86400)
        return {"token": self._access(student, sid, tv, now), "refresh_token": refresh,
                "expires_in": ACCESS_TOKEN_SECONDS}

    def _new_refresh(self, conn, student: str, sid: str, now: int, session_end: int) -> str:
        raw = "rt_" + secrets.token_urlsafe(32)
        conn.execute("INSERT INTO refresh_tokens(hash, sid, student, expires) VALUES (?,?,?,?)",
                     (_key(raw), sid, student, min(now + REFRESH_TOKEN_DAYS * 86400, session_end)))
        return raw

    def token(self, student: str) -> str:
        return self.issue_session(student)["token"]

    def verify_session(self, token: str) -> tuple[str, str]:
        """Return (student, sid) for a live token; raise AuthError for anything else."""
        try:
            student, exp, tv, sid, mac = token.split(".")
            exp_i, tv_i = int(exp), int(tv)
        except (ValueError, AttributeError) as exc:
            raise AuthError("malformed token") from exc
        expected = self._mac(f"{student}.{exp}.{tv}.{sid}")
        if not hmac.compare_digest(expected.encode(), mac.encode("utf-8", "replace")):
            raise AuthError("invalid token")
        if exp_i < time.time():
            raise AuthError("token expired: refresh or sign in again")
        row = self.db.one(
            "SELECT a.token_version AS tv, s.expires AS s_exp, s.revoked_at AS revoked "
            "FROM auth_sessions s JOIN accounts a ON a.id = s.student "
            "WHERE s.sid=? AND s.student=?", (sid, student))
        if row is None or row["revoked"] is not None or row["s_exp"] < time.time():
            raise AuthError("signed out: sign in again")
        if int(row["tv"]) != tv_i:
            raise AuthError("credentials changed: sign in again")
        return student, sid

    def verify(self, token: str) -> str:
        return self.verify_session(token)[0]

    def refresh(self, refresh_token: str) -> dict:
        """Rotate: the presented refresh token is spent and a new pair is issued."""
        now = int(time.time())
        h = _key(refresh_token or "")
        reuse_sid: str | None = None
        out: dict | None = None
        with self.db.tx() as c:
            row = c.execute("SELECT * FROM refresh_tokens WHERE hash=?", (h,)).fetchone()
            if row is None:
                raise AuthError("invalid refresh token")
            sess = c.execute("SELECT s.expires AS s_exp, s.revoked_at AS revoked, "
                             "a.token_version AS tv FROM auth_sessions s JOIN accounts a "
                             "ON a.id=s.student WHERE s.sid=?", (row["sid"],)).fetchone()
            if sess is None or sess["revoked"] is not None or sess["s_exp"] < now:
                raise AuthError("signed out: sign in again")
            if row["used_at"] is not None:
                reuse_sid = row["sid"]                    # a spent token came back: copied
                c.execute("UPDATE auth_sessions SET revoked_at=? WHERE sid=?", (now, reuse_sid))
                c.execute("DELETE FROM refresh_tokens WHERE sid=?", (reuse_sid,))
            elif row["expires"] < now:
                raise AuthError("refresh token expired: sign in again")
            else:
                c.execute("UPDATE refresh_tokens SET used_at=? WHERE hash=?", (now, h))
                new = self._new_refresh(c, row["student"], row["sid"], now, sess["s_exp"])
                out = {"token": self._access(row["student"], row["sid"], int(sess["tv"]), now),
                       "refresh_token": new, "expires_in": ACCESS_TOKEN_SECONDS}
        if out is None:
            raise AuthError("refresh token already used: session ended, sign in again")
        return out

    def logout(self, sid: str) -> None:
        now = int(time.time())
        with self.db.tx() as c:
            c.execute("UPDATE auth_sessions SET revoked_at=? WHERE sid=? AND revoked_at IS NULL",
                      (now, sid))
            c.execute("DELETE FROM refresh_tokens WHERE sid=?", (sid,))

    def logout_refresh(self, refresh_token: str) -> None:
        """Sign out using only the refresh token (the access token may already be expired)."""
        row = self.db.one("SELECT sid FROM refresh_tokens WHERE hash=?", (_key(refresh_token or ""),))
        if row is not None:
            self.logout(row["sid"])

    def logout_all(self, student: str) -> None:
        """Every device: bump the account's token version and drop all sessions."""
        with self.db.tx() as c:
            c.execute("UPDATE accounts SET token_version=token_version+1 WHERE id=?", (student,))
            c.execute("DELETE FROM auth_sessions WHERE student=?", (student,))
            c.execute("DELETE FROM refresh_tokens WHERE student=?", (student,))

    def change_password(self, student: str, current: str, new: str) -> dict:
        """Verify the current password, set the new one, end EVERY session, and start a fresh one."""
        if len(new) < 8:
            raise AuthError("use a password of at least 8 characters")
        if not self.check_password(student, current):
            raise AuthError("current password is wrong")
        with self.db.tx() as c:
            c.execute("UPDATE accounts SET pw_hash=?, token_version=token_version+1 WHERE id=?",
                      (_hash(new), student))
            c.execute("DELETE FROM auth_sessions WHERE student=?", (student,))
            c.execute("DELETE FROM refresh_tokens WHERE student=?", (student,))
        return self.issue_session(student)

    # ------------------------------------------------------------ password reset
    def _reset_mac(self, rid: str, exp: int, student: str, pw_hash: str) -> str:
        """Binds the link to the password it replaces: once the password changes, old links die."""
        fp = hashlib.sha256(pw_hash.encode()).hexdigest()[:16]
        return self._mac(f"pwreset|{rid}|{exp}|{student}|{fp}")

    def request_reset(self, email: str) -> str | None:
        """Create a reset link token for the address, or None when no account has it.

        Both branches do the same work (one hash, one insert) so the response time does not say
        whether the address is registered; the caller sends mail only for a real token.
        """
        row = self.db.one("SELECT id, pw_hash FROM accounts WHERE email=?", (email.strip().lower(),))
        now = int(time.time())
        rid, exp = secrets.token_urlsafe(12), now + RESET_LINK_MINUTES * 60
        student, pw_hash = (row["id"], row["pw_hash"]) if row else ("", "no-account")
        token = f"pr1.{rid}.{exp}.{self._reset_mac(rid, exp, student, pw_hash)}"
        with self.db.tx() as c:
            c.execute("INSERT INTO password_resets(id, student, created, expires) VALUES (?,?,?,?)",
                      (rid, student, now, exp))
        return token if row else None

    def reset_password(self, token: str, new_password: str) -> str:
        """Spend a reset link: set the password, end every session on every device. Returns the
        student id. Raises ResetLinkInvalid for any bad link, AuthError for a weak password."""
        now = int(time.time())
        try:
            tag, rid, exp, mac = (token or "").split(".")
            exp_i = int(exp)
        except ValueError:
            tag, rid, exp_i, mac = "", "", 0, ""
        row = self.db.one("SELECT r.student AS student, r.used_at AS used, a.pw_hash AS pw_hash "
                          "FROM password_resets r LEFT JOIN accounts a ON a.id=r.student WHERE r.id=?",
                          (rid,))
        student = row["student"] if row and row["pw_hash"] else ""
        expected = self._reset_mac(rid, exp_i, student, row["pw_hash"] if row and row["pw_hash"]
                                   else "no-account")
        good = hmac.compare_digest(expected.encode(), mac.encode("utf-8", "replace"))
        if not (tag == "pr1" and good and row and student and row["used"] is None and exp_i >= now):
            raise ResetLinkInvalid("this reset link is invalid or has expired")
        if len(new_password) < 8:
            raise AuthError("use a password of at least 8 characters")
        with self.db.tx() as c:
            spent = c.execute("UPDATE password_resets SET used_at=? WHERE id=? AND used_at IS NULL",
                              (now, rid)).rowcount
            if not spent:                                   # lost a race with another use of the same link
                raise ResetLinkInvalid("this reset link is invalid or has expired")
            c.execute("UPDATE accounts SET pw_hash=?, token_version=token_version+1 WHERE id=?",
                      (_hash(new_password), student))
            c.execute("DELETE FROM auth_sessions WHERE student=?", (student,))
            c.execute("DELETE FROM refresh_tokens WHERE student=?", (student,))
            c.execute("UPDATE password_resets SET used_at=? WHERE student=? AND used_at IS NULL",
                      (now, student))                       # any other outstanding link is void too
        return student

    # ------------------------------------------------------------ rate limiting
    def blocked(self, key: str, limit: int, window: int = LOGIN_WINDOW_SECONDS) -> bool:
        row = self.db.one("SELECT COUNT(*) n FROM auth_throttle WHERE key=? AND at>?",
                          (_key(key), time.time() - window))
        return int(row["n"]) >= limit

    def record_failure(self, key: str) -> None:
        with self.db.tx() as c:
            c.execute("INSERT INTO auth_throttle(key, at) VALUES (?,?)", (_key(key), time.time()))

    def clear_failures(self, key: str) -> None:
        with self.db.tx() as c:
            c.execute("DELETE FROM auth_throttle WHERE key=?", (_key(key),))

    def sign_up(self, email: str, password: str, *, name: str = "", country: str = "",
                exam: str = "", exam_date: str | None = None, birth_year: int | None = None,
                guardian_email: str | None = None) -> dict:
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
        student = "s_" + secrets.token_hex(8)
        try:
            with self.db.tx() as c:
                c.execute("INSERT INTO accounts(id, email, pw_hash, name, country, exam, "
                          "exam_date, guardian_email, birth_year) VALUES (?,?,?,?,?,?,?,?,?)",
                          (student, email, _hash(password), name[:80], country[:2].upper(),
                           exam[:40], exam_date, guardian_email, birth_year))
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise AuthError("an account with this email exists: sign in instead") from exc
            raise
        return {"student_id": student, **self.issue_session(student),
                "consent_required": bool(minor)}

    def create_sso_account(self, email: str, name: str = "") -> str:
        """An account that signs in through a provider: no password (the stored value can never
        verify) and no birth year, so the age / guardian gate applies from the first request."""
        student = "s_" + secrets.token_hex(8)
        with self.db.tx() as c:
            c.execute("INSERT INTO accounts(id, email, pw_hash, name, country, exam) VALUES (?,?,?,?,?,?)",
                      (student, email.strip().lower(), UNUSABLE_HASH, name[:80], "", ""))
            cols = {r[1] for r in c.execute("PRAGMA table_info(accounts)")}
            if "email_verified_at" in cols:          # Google/Apple only issue verified addresses
                c.execute("UPDATE accounts SET email_verified_at=datetime('now') WHERE id=?", (student,))
        return student

    def sign_in(self, email: str, password: str) -> dict:
        row = self.db.one("SELECT id, pw_hash FROM accounts WHERE email=?",
                          (email.strip().lower(),))
        if row is not None and row["pw_hash"] == UNUSABLE_HASH:
            _burn_time(password)                 # an SSO-only account looks like any wrong password
            raise AuthError("email or password is wrong")
        if row is None:
            _burn_time(password)                 # same cost as a real check
            raise AuthError("email or password is wrong")
        if not _verify(password, row["pw_hash"]):
            raise AuthError("email or password is wrong")
        return {"student_id": row["id"], **self.issue_session(row["id"])}

    def check_password(self, student: str, password: str) -> bool:
        """Re-authentication for destructive actions (erasure, password change)."""
        row = self.db.one("SELECT pw_hash FROM accounts WHERE id=?", (student,))
        return row is not None and _verify(password, row["pw_hash"])

    def me(self, student: str) -> dict:
        row = self.db.one("SELECT * FROM accounts WHERE id=?", (student,))
        if row is None:
            raise AuthError("account not found")
        out = {k: row[k] for k in ("id", "email", "name", "country", "exam", "exam_date", "birth_year")}
        out["email_verified"] = bool("email_verified_at" in row.keys() and row["email_verified_at"])
        out["phone_verified"] = bool("phone_verified_at" in row.keys() and row["phone_verified_at"])
        out["phone_masked"] = row["phone_masked"] if out["phone_verified"] else None
        if row["exam_date"]:
            out["days_to_exam"] = (date.fromisoformat(row["exam_date"]) - date.today()).days
        return out

    def update_profile(self, student: str, **fields) -> None:
        """Correct profile fields (right to correction). Keys present in `fields` are written; a
        None value clears exam / exam_date / country. Validates everything before writing."""
        allowed = {"name", "country", "exam", "exam_date"}
        bad = set(fields) - allowed
        if bad:
            raise AuthError("cannot change: " + ", ".join(sorted(bad)))
        sets: dict[str, object] = {}
        if "name" in fields:
            name = " ".join((fields["name"] or "").split())
            if len(name) > 80 or any(ord(ch) < 32 for ch in name):
                raise AuthError("name must be at most 80 characters, without control characters")
            sets["name"] = name
        if "country" in fields:
            cc = (fields["country"] or "").strip().upper()
            if cc and not re.fullmatch(r"[A-Z]{2}", cc):
                raise AuthError("country is a two-letter code such as IN or US")
            sets["country"] = cc
        if "exam" in fields:
            exam = (fields["exam"] or "").strip()
            if exam and not re.fullmatch(r"[A-Za-z0-9_ .\-]{1,40}", exam):
                raise AuthError("exam may use letters, digits, spaces, dots, dashes and underscores")
            sets["exam"] = exam
        if "exam_date" in fields:
            d = fields["exam_date"]
            if d:
                try:
                    parsed = date.fromisoformat(d)
                except ValueError as exc:
                    raise AuthError("exam_date must be YYYY-MM-DD") from exc
                if not date.today() <= parsed <= date.today().replace(year=date.today().year + 5):
                    raise AuthError("exam_date must be today or later, within five years")
            sets["exam_date"] = d or None
        if not sets:
            return
        cols = ", ".join(f"{k}=?" for k in sets)
        with self.db.tx() as c:
            c.execute(f"UPDATE accounts SET {cols} WHERE id=?", (*sets.values(), student))

    def update(self, student: str, *, exam: str | None = None, exam_date: str | None = None
               ) -> None:
        if exam_date:
            date.fromisoformat(exam_date)
        with self.db.tx() as c:
            c.execute("UPDATE accounts SET exam=COALESCE(?, exam), "
                      "exam_date=COALESCE(?, exam_date) WHERE id=?", (exam, exam_date, student))
