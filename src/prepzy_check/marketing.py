"""Optional-consent records, starting with marketing email (kept apart from service email).

Service email (verification, password reset, guardian links, receipts) is sent because the account
needs it and is never switched off here. Marketing email (offers, product news) needs the student's
own opt-in: GDPR Art. 6(1)(a)/7, PECR/ePrivacy, CCPA/CPRA opt-out and DPDP s.6 consent. Rules:

  * default OFF; nothing is pre-ticked and sign-up never opts anyone in;
  * every change is an append-only row in `consent_log` (when, which text version, which channel),
    so the evidence of both the grant and the withdrawal survives; the current state is the newest row;
  * withdrawing is always allowed and as easy as granting; granting is refused for accounts the
    AI-consent rule (consent.py) does not clear: unknown age, under 13 (COPPA), or a minor with no
    verified guardian consent;
  * a signed one-click unsubscribe token (no sign-in, no expiry) is provided for the footer / the
    List-Unsubscribe header of any future marketing message.
Any future sender MUST call `may_email(student)` first; tests/test_v16_journey.py pins this.
No marketing message is sent by the product today.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone

from prepzy_check import consent
from prepzy_check.db import Store

MARKETING = "marketing_email"
PURPOSES = (MARKETING,)
TEXT_VERSION = "2026-11-v1"
TEXTS = {MARKETING: "Send me occasional Prepzy offers and product news by email. "
                    "Account and security emails are separate and always sent. "
                    "You can turn this off at any time in Settings or with the link in any such email."}

SCHEMA = """
CREATE TABLE IF NOT EXISTS consent_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, purpose TEXT NOT NULL,
  granted INTEGER NOT NULL, at TEXT NOT NULL, text_version TEXT NOT NULL, source TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS consent_log_student ON consent_log(student, purpose, id);
"""


class ConsentRefused(Exception):
    pass


class Consents:
    def __init__(self, store: Store, secret: bytes) -> None:
        self.db, self._secret = store, secret
        with store.tx() as c:
            for stmt in SCHEMA.split(";"):
                if stmt.strip():
                    c.execute(stmt)

    def granted(self, student: str, purpose: str = MARKETING) -> bool:
        row = self.db.one("SELECT granted FROM consent_log WHERE student=? AND purpose=? "
                          "ORDER BY id DESC LIMIT 1", (student, purpose))
        return bool(row and row["granted"])

    may_email = granted

    def state(self, student: str) -> dict:
        out = {}
        for p in PURPOSES:
            row = self.db.one("SELECT granted, at FROM consent_log WHERE student=? "
                              "AND purpose=? ORDER BY id DESC LIMIT 1", (student, p))
            out[p] = {"granted": bool(row and row["granted"]), "changed_at": row["at"] if row else None,
                      "text": TEXTS[p], "text_version": TEXT_VERSION}
        out["service_email"] = {"granted": True, "changeable": False,
                                "note": "Account, security and receipt emails are always sent."}
        return out

    def set(self, student: str, purpose: str, granted: bool, source: str = "settings") -> dict:
        if purpose not in PURPOSES:
            raise ConsentRefused("unknown consent")
        if granted:
            status = consent.student_status(self.db, student)
            if status != consent.ALLOWED:
                raise ConsentRefused(consent.refusal(status, "Marketing email"))
        if self.granted(student, purpose) != granted:        # record real changes only
            with self.db.tx() as c:
                c.execute("INSERT INTO consent_log(student, purpose, granted, at, text_version, source) "
                          "VALUES (?,?,?,?,?,?)", (student, purpose, int(granted),
                                                   datetime.now(timezone.utc).isoformat(), TEXT_VERSION, source))
        return self.state(student)

    # ---------------------------------------------------------- one-click unsubscribe
    def _mac(self, student: str) -> str:
        return hmac.new(self._secret, f"unsub|{student}".encode(), hashlib.sha256).hexdigest()[:32]

    def unsubscribe_token(self, student: str) -> str:
        return f"mu1.{student}.{self._mac(student)}"

    def unsubscribe(self, token: str) -> bool:
        try:
            tag, student, mac = (token or "").split(".")
        except ValueError:
            return False
        if tag != "mu1" or not hmac.compare_digest(mac.encode(), self._mac(student).encode()):
            return False
        self.set(student, MARKETING, False, source="unsubscribe_link")
        return True
