"""Guardian (parent) consent for students under 18: ask, confirm, revoke, with evidence.

Flow
  1. The student, whose account says they may be a minor, asks (`request`). Prepzy emails the
     guardian a signed, single-use, 7-day link. Asking again voids earlier links.
  2. The guardian opens the link, reads the consent text (`preview`) and approves (`confirm`) or
     declines (`decline`). Approval writes `accounts.guardian_consent_at`, which the single rule in
     consent.py reads, and stores evidence in `guardian_consents`: time, consent-text version and
     SHA-256, a keyed hash of the guardian's IP and of their email, and the name they typed.
  3. The confirmation email carries a revoke link. `revoke` (by that link, or by the student
     signing in) clears `guardian_consent_at` at once and stamps the evidence row.

What this proves, and what it does not: control of the mailbox the student named, at the time of
approval, and that a person read and accepted a specific text. It does NOT prove the person is the
child's parent or an adult. Anyone can name an email address they control. That is "email plus"
level at best; whether it satisfies India's DPDP Act or COPPA is for counsel (docs/34, docs/29).
Consent never unlocks an under-13 account (consent.py).

Tokens never carry data a stranger could use: they are random ids plus an HMAC under
PREPZY_AUTH_SECRET, bound to the request, the student and the guardian address. Spending a link is
atomic (`UPDATE ... WHERE used_at IS NULL`), so two clicks cannot both succeed.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import datetime, timezone

from prepzy_check import consent
from prepzy_check.accounts import EMAIL
from prepzy_check.db import Store
from prepzy_check.errors import ApiError

REQUEST_LINK_DAYS = 7
REQUESTS_PER_STUDENT_PER_DAY = 3
REQUESTS_PER_IP_PER_HOUR = 20


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mask_email(email: str) -> str:
    """g***@example.com: enough for the student to recognise it, not enough to harvest."""
    local, _, domain = (email or "").partition("@")
    return f"{local[:1]}***@{domain}" if local and domain else ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _invalid(detail: str = "this link is invalid, has expired or was already used") -> ApiError:
    return ApiError(410, "consent_link_invalid", detail)


class Guardian:
    def __init__(self, store: Store, secret: bytes) -> None:
        self.db, self._secret = store, secret

    # ------------------------------------------------------------------ tokens
    def _mac(self, body: str) -> str:
        return hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()

    def ip_hash(self, ip: str) -> str:
        return self._mac("ip|" + ip)[:32]

    def _request_token(self, rid: str, exp: int, student: str, email: str) -> str:
        return f"gc1.{rid}.{exp}.{self._mac(f'guardian-consent|{rid}|{exp}|{student}|{_sha(email.lower())}')}"

    def _revoke_token(self, cid: str, student: str) -> str:
        return f"gr1.{cid}.{self._mac(f'guardian-revoke|{cid}|{student}')}"

    def _open_request(self, token: str) -> dict:
        """The live request row for a token, or ApiError(410). Does not spend it."""
        try:
            tag, rid, exp, mac = (token or "").split(".")
            exp_i = int(exp)
        except ValueError:
            tag, rid, exp_i, mac = "", "", 0, ""
        row = self.db.one("SELECT * FROM guardian_requests WHERE id=?", (rid,))
        student, email = (row["student"], row["guardian_email"]) if row else ("", "")
        expected = self._request_token(rid, exp_i, student, email).rsplit(".", 1)[1]
        ok = hmac.compare_digest(expected.encode(), mac.encode("utf-8", "replace"))
        if not (tag == "gc1" and ok and row and row["used_at"] is None and exp_i >= time.time()):
            raise _invalid()
        return dict(row)

    def _open_consent(self, token: str) -> dict:
        try:
            tag, cid, mac = (token or "").split(".")
        except ValueError:
            tag, cid, mac = "", "", ""
        row = self.db.one("SELECT * FROM guardian_consents WHERE id=?", (cid,))
        student = row["student"] if row else ""
        expected = self._revoke_token(cid, student).rsplit(".", 1)[1]
        if not (tag == "gr1" and row and hmac.compare_digest(expected.encode(),
                                                             mac.encode("utf-8", "replace"))):
            raise _invalid()
        return dict(row)

    # ------------------------------------------------------------------ status
    def status(self, student: str) -> dict:
        """What the student's app shows. `state`: adult | unknown_age | under_13 | none | pending |
        approved | declined | revoked."""
        acc = self.db.one("SELECT email, birth_year, guardian_email, guardian_consent_at FROM accounts "
                          "WHERE id=?", (student,))
        if acc is None:
            raise KeyError(student)
        rule = consent.external_processing_status(acc["birth_year"], acc["guardian_consent_at"])
        out = {"rule": rule, "guardian_email_hint": mask_email(acc["guardian_email"] or ""),
               "consent_at": acc["guardian_consent_at"],
               "text_version": consent.guardian_text_version(self.db, student) or consent.CONSENT_TEXT_VERSION,
               "can_request": False}
        if rule == consent.UNKNOWN:
            return {**out, "state": "unknown_age"}
        if rule == consent.UNDER_13:
            return {**out, "state": "under_13"}
        minor = acc["birth_year"] is not None and \
            datetime.now(timezone.utc).year - int(acc["birth_year"]) - 1 <= 18
        if acc["guardian_consent_at"]:
            return {**out, "state": "approved"}
        if not minor:
            return {**out, "state": "adult"}
        pending = self.db.one("SELECT created, expires FROM guardian_requests WHERE student=? AND "
                              "used_at IS NULL AND expires>? ORDER BY created DESC LIMIT 1",
                              (student, int(time.time())))
        last = self.db.one("SELECT outcome FROM guardian_requests WHERE student=? AND used_at IS NOT "
                           "NULL ORDER BY used_at DESC LIMIT 1", (student,))
        revoked = self.db.one("SELECT revoked_at FROM guardian_consents WHERE student=? AND revoked_at "
                              "IS NOT NULL ORDER BY revoked_at DESC LIMIT 1", (student,))
        out["can_request"] = True
        if pending:
            return {**out, "state": "pending", "requested_at": pending["created"],
                    "expires_at": pending["expires"]}
        if last and last["outcome"] == "declined":
            return {**out, "state": "declined"}
        if revoked:
            return {**out, "state": "revoked", "revoked_at": revoked["revoked_at"]}
        return {**out, "state": "none"}

    # ------------------------------------------------------------------ request
    def request(self, student: str, guardian_email: str | None) -> tuple[str, str, str]:
        """Create a link. Returns (token, guardian_email, student_first_name). Raises ApiError."""
        acc = self.db.one("SELECT email, name, birth_year, guardian_email, guardian_consent_at "
                          "FROM accounts WHERE id=?", (student,))
        st = self.status(student)
        if st["state"] == "unknown_age":
            raise ApiError(403, "age_unverified",
                           "tell us your age first: parent approval depends on it")
        if st["state"] == "under_13":
            raise ApiError(403, "under_13", "AI features are not available for accounts under 13")
        if st["state"] in ("adult", "approved"):
            raise ApiError(409, "consent_not_applicable",
                           "no parent approval is needed" if st["state"] == "adult"
                           else "a parent or guardian has already approved this account")
        email = (guardian_email or acc["guardian_email"] or "").strip()
        if not EMAIL.match(email):
            raise ApiError(422, "guardian_email_required", "enter your parent or guardian's email address")
        if email.lower() == (acc["email"] or "").lower():
            raise ApiError(422, "guardian_email_same",
                           "use your parent or guardian's own email, not your own")
        now = int(time.time())
        rid, exp = secrets.token_urlsafe(12), now + REQUEST_LINK_DAYS * 86400
        with self.db.tx() as c:
            c.execute("UPDATE guardian_requests SET used_at=?, outcome='superseded' WHERE student=? "
                      "AND used_at IS NULL", (now, student))
            c.execute("INSERT INTO guardian_requests(id, student, guardian_email, created, expires) "
                      "VALUES (?,?,?,?,?)", (rid, student, email, now, exp))
            c.execute("UPDATE accounts SET guardian_email=? WHERE id=?", (email, student))
        first = (acc["name"] or "").split(" ")[0][:40]
        return self._request_token(rid, exp, student, email), email, first

    # ------------------------------------------------------------------ the guardian's side
    def preview(self, token: str) -> dict:
        """What the guardian sees before deciding. Never spends the link."""
        if (token or "").startswith("gr1."):
            c = self._open_consent(token)
            return {"kind": "revoke", "revoked": c["revoked_at"] is not None,
                    "confirmed_at": c["confirmed_at"], "text_version": c["text_version"]}
        req = self._open_request(token)
        acc = self.db.one("SELECT name FROM accounts WHERE id=?", (req["student"],))
        first = ((acc["name"] if acc else "") or "").split(" ")[0][:40]
        return {"kind": "approve", "student_first_name": first or None,
                "text": consent.consent_text(), "text_version": consent.CONSENT_TEXT_VERSION,
                "expires_at": req["expires"]}

    def confirm(self, token: str, *, agree: bool, guardian_name: str, ip: str) -> tuple[str, str]:
        """Approve. Returns (student id, revoke token). Raises ApiError."""
        req = self._open_request(token)
        if not agree:
            raise ApiError(422, "invalid_input", "tick the box to confirm that you have read and agree")
        name = " ".join((guardian_name or "").split())[:80]
        if len(name) < 2:
            raise ApiError(422, "invalid_input", "type your full name to sign")
        student = req["student"]
        if self.status(student)["state"] in ("under_13", "unknown_age", "adult", "approved"):
            raise ApiError(409, "consent_not_applicable", "this account cannot be approved from this link")
        cid, now = "gcn_" + secrets.token_urlsafe(12), _now_iso()
        text = consent.consent_text()
        with self.db.tx() as c:
            spent = c.execute("UPDATE guardian_requests SET used_at=?, outcome='confirmed' WHERE id=? "
                              "AND used_at IS NULL", (int(time.time()), req["id"])).rowcount
            if not spent:
                raise _invalid()
            c.execute("INSERT INTO guardian_consents(id, student, request_id, guardian_email_hash, "
                      "guardian_name, confirmed_at, ip_hash, text_version, text_sha256) "
                      "VALUES (?,?,?,?,?,?,?,?,?)",
                      (cid, student, req["id"], _sha(req["guardian_email"].lower()), name, now,
                       self.ip_hash(ip), consent.CONSENT_TEXT_VERSION, _sha(text)))
            c.execute("UPDATE accounts SET guardian_consent_at=? WHERE id=?", (now, student))
            c.execute("UPDATE guardian_requests SET used_at=?, outcome='superseded' WHERE student=? "
                      "AND used_at IS NULL", (int(time.time()), student))
        return student, self._revoke_token(cid, student)

    def decline(self, token: str) -> str:
        req = self._open_request(token)
        with self.db.tx() as c:
            spent = c.execute("UPDATE guardian_requests SET used_at=?, outcome='declined' WHERE id=? "
                              "AND used_at IS NULL", (int(time.time()), req["id"])).rowcount
        if not spent:
            raise _invalid()
        return req["student"]

    # ------------------------------------------------------------------ revoke
    def revoke_by_token(self, token: str) -> tuple[str, bool]:
        """Guardian withdraws approval from the email link. Idempotent. Returns (student, changed)."""
        row = self._open_consent(token)
        return row["student"], self._revoke(row["student"], "guardian")

    def revoke_by_student(self, student: str) -> bool:
        """The signed-in student withdraws approval (it only ever makes the account safer)."""
        return self._revoke(student, "student")

    def _revoke(self, student: str, who: str) -> bool:
        now = _now_iso()
        with self.db.tx() as c:
            acc = c.execute("SELECT guardian_consent_at FROM accounts WHERE id=?", (student,)).fetchone()
            changed = bool(acc and acc["guardian_consent_at"])
            c.execute("UPDATE accounts SET guardian_consent_at=NULL WHERE id=?", (student,))
            c.execute("UPDATE guardian_consents SET revoked_at=?, revoked_by=? WHERE student=? AND "
                      "revoked_at IS NULL", (now, who, student))
        return changed
