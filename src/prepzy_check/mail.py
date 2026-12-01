"""SMTP transport for transactional e-mail (works with any SMTP relay, including Amazon SES's SMTP interface).

Used by `notifications.Mailer`, which keeps the interface the rest of the code already calls
(`send`, `available`, `outbox`, `public_url`). This module only knows how to deliver one message safely:

  * TLS is on by default and certificates are VERIFIED (`ssl.create_default_context()`): STARTTLS on port
    587 or implicit TLS on 465 (PREPZY_SMTP_TLS=starttls|ssl). `none` exists for a local mail catcher and is
    refused in production unless PREPZY_LOCAL_STACK=1.
  * Every network operation has a timeout (PREPZY_SMTP_TIMEOUT, default 15 s).
  * Transient failures (dropped connection, timeout, 4xx such as SES throttling) are retried with exponential
    back-off and jitter, up to PREPZY_SMTP_RETRIES attempts (default 3). Permanent ones (5xx, bad credentials,
    refused recipient, certificate errors) are not retried: retrying a 535 only risks locking the account.
  * Headers cannot be injected: the recipient must look like an address and line breaks are stripped from the
    subject.
  * Amazon SES: point PREPZY_SMTP_HOST at email-smtp.<region>.amazonaws.com (Mumbai: ap-south-1), use the SMTP
    credentials (not the IAM access key), a verified PREPZY_MAIL_FROM, and optionally
    PREPZY_SES_CONFIGURATION_SET to track bounces and complaints.
  * Logs name the outcome and the SMTP code, never the address or the message.

    PYTHONPATH=src python -m prepzy_check.mail check            # connect, TLS, AUTH, NOOP: no message sent
    PYTHONPATH=src python -m prepzy_check.mail send-test you@example.com
"""

from __future__ import annotations

import logging
import random
import re
import smtplib
import socket
import ssl
import sys
import time
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr

log = logging.getLogger("prepzy.mail")

ADDRESS = re.compile(r"^[^@\s<>\",;]+@[^@\s<>\",;]+\.[^@\s<>\",;]+$")


class MailError(Exception):
    """Delivery failed for good (after retries, or because retrying cannot help)."""

    def __init__(self, reason: str, transient: bool = False) -> None:
        super().__init__(reason)
        self.reason, self.transient = reason, transient


def is_transient(exc: BaseException) -> bool:
    if isinstance(exc, ssl.SSLCertVerificationError):
        return False
    if isinstance(exc, (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused,
                        smtplib.SMTPNotSupportedError, smtplib.SMTPHeloError)):
        return False
    if isinstance(exc, smtplib.SMTPResponseException):          # includes SenderRefused, DataError, Connect
        return 400 <= exc.smtp_code < 500
    if isinstance(exc, (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, socket.timeout,
                        TimeoutError, ConnectionError, ssl.SSLError)):
        return True
    return isinstance(exc, OSError)


def describe(exc: BaseException) -> str:
    """A log-safe description: exception type and SMTP code only (messages can echo addresses)."""
    code = getattr(exc, "smtp_code", None)
    if code is None and isinstance(exc, smtplib.SMTPRecipientsRefused) and exc.recipients:
        code = next(iter(exc.recipients.values()))[0]          # (code, reason) per recipient; reason may name it
    return f"{type(exc).__name__}" + (f" {code}" if code else "")


class SmtpTransport:
    def __init__(self, env, sleep=time.sleep, rng: random.Random | None = None) -> None:
        self.env = env
        self.sleep = sleep
        self.rng = rng or random.Random()

    # --- configuration
    @property
    def host(self) -> str:
        return (self.env.get("PREPZY_SMTP_HOST") or "").strip()

    @property
    def tls(self) -> str:
        mode = (self.env.get("PREPZY_SMTP_TLS") or "").strip().lower()
        if not mode:
            mode = "ssl" if (self.env.get("PREPZY_SMTP_SSL") or "") in {"1", "true", "yes"} else "starttls"
        if mode not in {"starttls", "ssl", "none"}:
            raise ValueError("PREPZY_SMTP_TLS must be starttls, ssl or none")
        return mode

    @property
    def port(self) -> int:
        default = 465 if self.tls == "ssl" else 587
        return int(self.env.get("PREPZY_SMTP_PORT") or default)

    @property
    def timeout(self) -> float:
        return float(self.env.get("PREPZY_SMTP_TIMEOUT") or 15)

    @property
    def attempts(self) -> int:
        return max(1, int(self.env.get("PREPZY_SMTP_RETRIES") or 3))

    @property
    def sender(self) -> str:
        return self.env.get("PREPZY_MAIL_FROM") or "Prepzy <no-reply@localhost>"

    def allows_plaintext(self) -> bool:
        return (self.env.get("PREPZY_ENV") != "production"
                or (self.env.get("PREPZY_LOCAL_STACK") or "") in {"1", "true", "yes"})

    # --- building
    def build(self, to: str, subject: str, body: str) -> EmailMessage:
        if not ADDRESS.match(to or ""):
            raise MailError("recipient is not a plain address")
        msg = EmailMessage()
        msg["From"] = self.sender
        msg["To"] = to
        msg["Subject"] = re.sub(r"[\r\n]+", " ", subject).strip()[:200]
        domain = parseaddr(self.sender)[1].rpartition("@")[2] or "localhost"
        msg["Date"] = formatdate(localtime=False)
        msg["Message-ID"] = make_msgid(domain=domain)
        msg["Auto-Submitted"] = "auto-generated"          # account-safety mail: do not auto-reply to it
        msg["X-Auto-Response-Suppress"] = "All"
        cfg = (self.env.get("PREPZY_SES_CONFIGURATION_SET") or "").strip()
        if cfg:
            msg["X-SES-CONFIGURATION-SET"] = cfg
        msg.set_content(body)
        return msg

    # --- connecting
    def connect(self) -> smtplib.SMTP:
        mode = self.tls
        if mode == "none" and not self.allows_plaintext():
            raise MailError("plaintext SMTP is not allowed in production")
        ctx = ssl.create_default_context()
        if mode == "ssl":
            server = smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout, context=ctx)
        else:
            server = smtplib.SMTP(self.host, self.port, timeout=self.timeout)
            try:
                if mode == "starttls":
                    server.ehlo()
                    if not server.has_extn("starttls"):
                        raise smtplib.SMTPNotSupportedError("server does not offer STARTTLS")
                    server.starttls(context=ctx)
                    server.ehlo()
            except BaseException:
                server.close()
                raise
        try:
            if self.env.get("PREPZY_SMTP_USER"):
                server.login(self.env["PREPZY_SMTP_USER"], self.env.get("PREPZY_SMTP_PASSWORD", ""))
        except BaseException:
            server.close()
            raise
        return server

    # --- delivering
    def deliver(self, to: str, subject: str, body: str, kind: str = "account") -> None:
        """Send one message, retrying transient failures. Raises MailError when it cannot be delivered."""
        msg = self.build(to, subject, body)
        last = ""
        for attempt in range(1, self.attempts + 1):
            try:
                with self.connect() as server:
                    server.send_message(msg)
                log.info("mail sent", extra={"kind": kind, "attempt": attempt})
                return
            except MailError:
                raise
            except Exception as exc:
                last = describe(exc)
                transient = is_transient(exc)
                if not transient or attempt == self.attempts:
                    log.error("mail not delivered", extra={"kind": kind, "attempt": attempt, "reason": last,
                                                           "transient": transient})
                    raise MailError(last, transient) from None
                delay = min(30.0, 1.0 * (4 ** (attempt - 1))) * self.rng.uniform(0.8, 1.2)
                log.warning("mail attempt failed, will retry", extra={"kind": kind, "attempt": attempt,
                                                                      "reason": last, "retry_in_s": round(delay, 1)})
                self.sleep(delay)
        raise MailError(last or "unknown", True)           # pragma: no cover

    def check(self) -> str:
        """Open a connection, negotiate TLS, authenticate, NOOP, quit. Returns a one-line report."""
        with self.connect() as server:
            code, _ = server.noop()
        return f"ok: {self.host}:{self.port} tls={self.tls} auth={'yes' if self.env.get('PREPZY_SMTP_USER') else 'no'} noop={code}"


def main(argv: list[str] | None = None) -> int:
    import os
    args = argv if argv is not None else sys.argv[1:]
    t = SmtpTransport(os.environ)
    if not t.host:
        print("PREPZY_SMTP_HOST is not set", file=sys.stderr)
        return 2
    try:
        if args[:1] == ["check"]:
            print(t.check())
            return 0
        if args[:1] == ["send-test"] and len(args) == 2:
            t.deliver(args[1], "Prepzy test message", "If you can read this, outbound mail works.\n", "test")
            print("sent")
            return 0
    except (MailError, OSError, smtplib.SMTPException, ValueError) as exc:
        print(f"failed: {describe(exc)}: {exc}", file=sys.stderr)
        return 1
    print("usage: python -m prepzy_check.mail [check | send-test ADDRESS]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
