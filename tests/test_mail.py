"""SMTP delivery (mail.py) behind the Mailer interface: TLS verification, timeouts, retry, no PII in logs."""

import logging
import smtplib
import socket
import ssl
import threading

import pytest

from prepzy_check.mail import MailError, SmtpTransport, is_transient
from prepzy_check.notifications import Mailer

ADDR = "student.private@example.test"


class FakeSMTP:
    """Stands in for smtplib.SMTP/SMTP_SSL; `script` is a list of exceptions (or None) per connection attempt."""
    log: list = []
    script: list = []

    def __init__(self, host, port, timeout=None, context=None, **kw):
        type(self).log.append(("connect", host, port, timeout, type(self).__name__))
        self.context = context
        self.step = type(self).script.pop(0) if type(self).script else None
        if isinstance(self.step, BaseException) and getattr(self.step, "_at", "connect") == "connect":
            raise self.step

    def ehlo(self): pass
    def has_extn(self, name): return True
    def starttls(self, context=None):
        type(self).log.append(("starttls", context))
    def login(self, user, password):
        type(self).log.append(("login", user))
        if isinstance(self.step, smtplib.SMTPAuthenticationError):
            raise self.step
    def send_message(self, msg):
        if isinstance(self.step, BaseException) and getattr(self.step, "_at", "connect") == "send":
            raise self.step
        type(self).log.append(("sent", msg))
    def noop(self): return (250, b"ok")
    def close(self): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False


class FakeSMTP_SSL(FakeSMTP):
    pass


@pytest.fixture
def fake(monkeypatch):
    FakeSMTP.log, FakeSMTP.script = [], []
    FakeSMTP_SSL.log, FakeSMTP_SSL.script = FakeSMTP.log, FakeSMTP.script
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP_SSL)
    return FakeSMTP


def _transport(**env):
    base = {"PREPZY_SMTP_HOST": "email-smtp.ap-south-1.amazonaws.com", "PREPZY_SMTP_USER": "AKIA-SMTP-USER",
            "PREPZY_SMTP_PASSWORD": "pw", "PREPZY_MAIL_FROM": "Prepzy <no-reply@prepzy.example>"}
    sleeps = []
    t = SmtpTransport({**base, **env}, sleep=sleeps.append)
    t.slept = sleeps
    return t


def test_starttls_is_default_and_verifies_certificates_and_hostname(fake):
    t = _transport()
    t.deliver(ADDR, "Reset", "link")
    kinds = [e[0] for e in fake.log]
    assert kinds == ["connect", "starttls", "login", "sent"]
    connect = fake.log[0]
    assert connect[1:] == ("email-smtp.ap-south-1.amazonaws.com", 587, 15.0, "FakeSMTP")
    ctx = fake.log[1][1]
    assert ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname is True


def test_implicit_tls_on_465_and_legacy_ssl_flag(fake):
    _transport(PREPZY_SMTP_TLS="ssl").deliver(ADDR, "s", "b")
    assert fake.log[0][2] == 465 and fake.log[0][4] == "FakeSMTP_SSL"
    fake.log.clear()
    _transport(PREPZY_SMTP_SSL="1").deliver(ADDR, "s", "b")          # the pre-v0.16 switch still works
    assert fake.log[0][2] == 465 and fake.log[0][4] == "FakeSMTP_SSL"


def test_timeout_and_port_are_configurable(fake):
    _transport(PREPZY_SMTP_TIMEOUT="4", PREPZY_SMTP_PORT="2587").deliver(ADDR, "s", "b")
    assert fake.log[0][2:4] == (2587, 4.0)


def test_transient_failures_are_retried_with_exponential_backoff(fake):
    fake.script[:] = [smtplib.SMTPServerDisconnected("gone"),
                      smtplib.SMTPResponseException(454, b"Throttling failure"), None]
    t = _transport()
    t.deliver(ADDR, "s", "b")
    assert [e[0] for e in fake.log].count("sent") == 1
    assert len(t.slept) == 2 and 0.8 <= t.slept[0] <= 1.2 and 3.2 <= t.slept[1] <= 4.8


def test_gives_up_after_the_configured_attempts(fake):
    fake.script[:] = [TimeoutError("t")] * 5
    t = _transport(PREPZY_SMTP_RETRIES="2")
    with pytest.raises(MailError) as e:
        t.deliver(ADDR, "s", "b")
    assert e.value.transient and len([x for x in fake.log if x[0] == "connect"]) == 2


@pytest.mark.parametrize("exc", [
    smtplib.SMTPRecipientsRefused({ADDR: (550, b"no such user")}),
    smtplib.SMTPAuthenticationError(535, b"bad credentials"),
    smtplib.SMTPSenderRefused(554, b"identity not verified", "x@y.zz"),
    ssl.SSLCertVerificationError("self signed"),
])
def test_permanent_failures_are_not_retried(fake, exc):
    assert not is_transient(exc)
    fake.script[:] = [exc]
    t = _transport()
    with pytest.raises(MailError) as e:
        t.deliver(ADDR, "s", "b")
    assert not e.value.transient
    assert len([x for x in fake.log if x[0] == "connect"]) == 1 and t.slept == []


def test_recipient_and_subject_cannot_inject_headers(fake):
    t = _transport()
    for bad in (f"{ADDR}\r\nBcc: attacker@example.test", f"a@b.co, c@d.ee", "no-at-sign", "<a@b.co>"):
        with pytest.raises(MailError):
            t.deliver(bad, "s", "b")
    t.deliver(ADDR, "Reset\r\nBcc: attacker@example.test", "b")
    msg = [e for e in fake.log if e[0] == "sent"][0][1]
    assert "\n" not in msg["Subject"] and msg["Bcc"] is None


def test_message_headers_for_ses_and_auto_responders(fake):
    _transport(PREPZY_SES_CONFIGURATION_SET="prepzy-prod").deliver(ADDR, "Reset", "link here")
    msg = [e for e in fake.log if e[0] == "sent"][0][1]
    assert msg["From"] == "Prepzy <no-reply@prepzy.example>" and msg["To"] == ADDR
    assert msg["X-SES-CONFIGURATION-SET"] == "prepzy-prod" and msg["Auto-Submitted"] == "auto-generated"
    assert msg["Message-ID"].endswith("@prepzy.example>") and msg["Date"]
    assert msg.get_content().strip() == "link here"


def test_plaintext_only_outside_production_or_in_the_local_stack(fake):
    _transport(PREPZY_SMTP_TLS="none").deliver(ADDR, "s", "b")                    # development: fine
    assert [e[0] for e in fake.log] == ["connect", "login", "sent"]            # no starttls
    prod = _transport(PREPZY_SMTP_TLS="none", PREPZY_ENV="production")
    with pytest.raises(MailError, match="plaintext"):
        prod.deliver(ADDR, "s", "b")
    _transport(PREPZY_SMTP_TLS="none", PREPZY_ENV="production", PREPZY_LOCAL_STACK="1").deliver(ADDR, "s", "b")
    with pytest.raises(ValueError):
        _ = SmtpTransport({"PREPZY_SMTP_TLS": "tls1.0"}).tls


def test_logs_never_contain_the_address_or_the_message(fake, caplog):
    caplog.set_level(logging.DEBUG)
    fake.script[:] = [smtplib.SMTPServerDisconnected(f"lost connection while sending to {ADDR}"),
                      smtplib.SMTPRecipientsRefused({ADDR: (550, b"unknown")})]
    t = _transport()
    with pytest.raises(MailError):
        t.deliver(ADDR, "Secret subject", "https://app.example/#reset/SECRET-TOKEN-VALUE")
    text = " ".join(r.getMessage() + " " + str(r.__dict__) for r in caplog.records)
    assert ADDR not in text and "SECRET-TOKEN-VALUE" not in text and "Secret subject" not in text
    assert "SMTPServerDisconnected" in text and "550" in text


def test_mailer_sends_in_the_background_and_counts_failures(fake):
    env = {"PREPZY_SMTP_HOST": "smtp.example.test", "PREPZY_ENV": "production"}
    ok = Mailer(env=env, transport=_transport())
    assert ok.send(ADDR, "s", "b") is True
    assert ok.flush() and [e[0] for e in fake.log].count("sent") == 1 and ok.failed == 0
    fake.script[:] = [smtplib.SMTPRecipientsRefused({ADDR: (550, b"x")})]
    bad = Mailer(env=env, transport=_transport())
    assert bad.send(ADDR, "s", "b") is True              # the request is never told: no enumeration signal
    assert bad.flush() and bad.failed == 1
    ok.close(); bad.close()


def test_dev_mode_keeps_the_outbox_and_logs_on_the_dev_logger(caplog):
    caplog.set_level(logging.INFO)
    m = Mailer(env={})
    assert m.send(ADDR, "Reset", "open https://x/#reset/abc") is True
    assert m.last(to=ADDR)["body"].endswith("abc")
    assert [r.name for r in caplog.records if ADDR in r.getMessage()] == ["prepzy.mail.dev"]
    prod = Mailer(env={"PREPZY_ENV": "production"})
    assert prod.send(ADDR, "s", "b") is False and prod.outbox == []


# ----------------------------------------------------------------------- a real socket, a real TLS handshake
class MiniSMTP:
    """A tiny SMTP server (EHLO, STARTTLS, MAIL, RCPT, DATA, QUIT) that records messages."""

    def __init__(self, tls_context=None):
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.messages, self.ctx = [], tls_context
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._session, args=(conn,), daemon=True).start()

    def _session(self, conn):
        f = conn.makefile("rwb")
        def say(line): f.write(line.encode() + b"\r\n"); f.flush()
        try:
            say("220 mini ESMTP")
            data = None
            while True:
                line = f.readline()
                if not line:
                    return
                cmd = line.decode().strip()
                up = cmd.upper()
                if up.startswith("EHLO"):
                    say("250-mini"); say("250-STARTTLS" if self.ctx and not isinstance(conn, ssl.SSLSocket) else "250-8BITMIME"); say("250 SIZE 100000")
                elif up == "STARTTLS":
                    say("220 go ahead")
                    conn = self.ctx.wrap_socket(conn, server_side=True)
                    f = conn.makefile("rwb")
                elif up.startswith(("MAIL", "RCPT")):
                    say("250 ok")
                elif up == "DATA":
                    say("354 end with ."); data = []
                    while True:
                        l = f.readline().decode()
                        if l == ".\r\n":
                            break
                        data.append(l)
                    self.messages.append("".join(data)); say("250 queued")
                elif up == "QUIT":
                    say("221 bye"); return
                else:
                    say("250 ok")
        except (OSError, ssl.SSLError):
            return
        finally:
            try: conn.close()
            except OSError: pass

    def close(self):
        self.sock.close()


def test_real_delivery_over_a_socket_without_tls_in_development():
    srv = MiniSMTP()
    try:
        env = {"PREPZY_SMTP_HOST": "127.0.0.1", "PREPZY_SMTP_PORT": str(srv.port), "PREPZY_SMTP_TLS": "none",
               "PREPZY_MAIL_FROM": "Prepzy <no-reply@prepzy.example>"}
        m = Mailer(env=env)
        assert m.send(ADDR, "Reset your password", "open https://app.example/#reset/tok") is True
        assert m.flush(10) and m.failed == 0
        assert len(srv.messages) == 1
        assert f"To: {ADDR}" in srv.messages[0] and "Subject: Reset your password" in srv.messages[0]
        assert "https://app.example/#reset/tok" in srv.messages[0]
        m.close()
    finally:
        srv.close()


@pytest.fixture
def selfsigned(tmp_path):
    cryptography = pytest.importorskip("cryptography")
    import datetime
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1))
            .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(__import__("ipaddress").ip_address("127.0.0.1"))]), False)
            .sign(key, hashes.SHA256()))
    crt, k = tmp_path / "c.pem", tmp_path / "k.pem"
    crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    k.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()))
    return crt, k


def test_starttls_against_an_untrusted_certificate_fails_closed_without_retrying(selfsigned):
    crt, key = selfsigned
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(crt, key)
    srv = MiniSMTP(server_ctx)
    try:
        t = SmtpTransport({"PREPZY_SMTP_HOST": "127.0.0.1", "PREPZY_SMTP_PORT": str(srv.port),
                           "PREPZY_SMTP_TIMEOUT": "5"}, sleep=lambda s: pytest.fail("must not retry"))
        with pytest.raises(MailError) as e:
            t.deliver(ADDR, "s", "b")
        assert not e.value.transient and "SSLCertVerificationError" in e.value.reason
        assert srv.messages == []                                  # nothing was sent in the clear
    finally:
        srv.close()


def test_starttls_succeeds_when_the_certificate_is_trusted(selfsigned, monkeypatch):
    crt, key = selfsigned
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(crt, key)
    srv = MiniSMTP(server_ctx)
    monkeypatch.setenv("SSL_CERT_FILE", str(crt))                    # trust our throw-away CA, as a deploy would
    try:
        t = SmtpTransport({"PREPZY_SMTP_HOST": "127.0.0.1", "PREPZY_SMTP_PORT": str(srv.port),
                           "PREPZY_SMTP_TIMEOUT": "5"})
        t.deliver(ADDR, "Hello", "over verified TLS")
        assert len(srv.messages) == 1 and "over verified TLS" in srv.messages[0]
        assert t.check().startswith("ok: 127.0.0.1")
    finally:
        srv.close()
