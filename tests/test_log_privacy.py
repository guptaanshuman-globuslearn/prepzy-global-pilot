"""No e-mail address, token, password or student working text may reach a log.

The robustness journey (tests/test_robustness.py) drives one student through every feature and fires hostile
input at every route. Here it runs with ALL logging captured at DEBUG, twice over:
  * the raw log records (what the code itself passed to a logger), and
  * the final JSON stream (what an operator's log pipeline would receive, after scrubbing).
Both are scanned for e-mail addresses, bearer/session/JWT/link tokens, passwords and sentinel working text.
The only raw record allowed to hold an address and a link is the development-mode mail log
(`prepzy.mail.dev`, never written in production); in the JSON stream even that one must be scrubbed.
"""

import io
import json
import logging
import re

import pytest
from fastapi.testclient import TestClient

import test_robustness as journey          # the same journey, same fixtures, same hostile inputs
from prepzy_check import observability as O
from prepzy_check.api import create_app
from prepzy_check.db import Store

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
TOKENISH = [
    re.compile(r"\bs_[0-9a-f]{16}\.\d+\.\d+\.[0-9a-f]+\.[0-9a-f]+\b"),      # a signed access token
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=\-]{8,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\."),                              # JWT
    re.compile(r"#(?:verify|reset|guardian)/[A-Za-z0-9_\-]{16,}"),         # single-use link tokens
    re.compile(r"\b[0-9a-f]{40,}\b"),                                      # long hex secrets/signatures
]
SENTINELS = ["SENTINEL-WORKING-4417", "sentinel.student@example.test", "SentinelPass!7713",
             "SENTINEL-ESSAY-TEXT-9921", "sentinel.guardian@example.test"]


class Capture(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record):
        self.records.append(record)


def _raw_text(r: logging.LogRecord) -> str:
    extra = {k: v for k, v in r.__dict__.items() if k not in O.RESERVED and not k.startswith("_")}
    return r.getMessage() + " " + json.dumps(extra, default=str)


@pytest.fixture
def logs():
    stream = io.StringIO()
    O.configure_logging({"PREPZY_LOG_FORMAT": "json", "PREPZY_LOG_LEVEL": "DEBUG"}, stream=stream)
    cap = Capture()
    root = logging.getLogger()
    root.addHandler(cap)
    root.setLevel(logging.DEBUG)
    # The in-process HTTP client of the test harness logs every URL it requests (including the hostile ids
    # this journey sends). That is the CLIENT's log, not the server's, so it is kept out of the scan.
    client_loggers = [logging.getLogger(n) for n in ("httpx", "httpx2", "httpcore", "asyncio")]
    saved = [lg.propagate for lg in client_loggers]
    for lg in client_loggers:
        lg.propagate = False
    try:
        yield cap, stream
    finally:
        for lg, flag in zip(client_loggers, saved):
            lg.propagate = flag
        root.removeHandler(cap)
        O.configure_logging({})


def _scan(cap, stream):
    problems = []
    for r in cap.records:
        text = _raw_text(r)
        if r.name == "prepzy.mail.dev":
            continue                                       # development mailbox; checked in the JSON stream below
        for pat in [EMAIL, *TOKENISH]:
            m = pat.search(text)
            if m:
                problems.append(f"raw {r.name}: {m.group(0)[:60]!r}")
        for s in SENTINELS:
            if s in text:
                problems.append(f"raw {r.name}: sentinel {s}")
    out = stream.getvalue()
    for line in out.splitlines():
        for pat in [EMAIL, *TOKENISH]:
            m = pat.search(line.replace("[email]", "").replace("[token]", ""))
            if m:
                problems.append(f"json stream: {m.group(0)[:60]!r} in {line[:120]}")
        for s in SENTINELS:
            if s in line:
                problems.append(f"json stream: sentinel {s}")
    return problems


def _journey_client():
    import os
    os.environ["PREPZY_AUTH_SECRET"] = journey.SECRET
    return TestClient(create_app(serve_web=False, db=Store(":memory:")), raise_server_exceptions=False)


def test_the_robustness_journey_logs_no_personal_data(logs, monkeypatch):
    cap, stream = logs
    c = _journey_client()
    journey.test_student_journey_across_features(c)
    journey.test_no_route_returns_500_on_hostile_input(c, True)
    journey.test_photo_routes_survive_garbage_uploads(c)
    assert len(cap.records) > 20, "the journey produced almost no logs: the capture is not wired"
    assert _scan(cap, stream) == []


def test_sentinel_secrets_typed_into_every_input_never_appear(logs, monkeypatch):
    cap, stream = logs
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")), raise_server_exceptions=False)
    email, pw = "sentinel.student@example.test", "SentinelPass!7713"
    r = c.post("/v1/auth/signup", json={"email": email, "password": pw, "name": "Sentinel Student",
                                        "birth_year": 1990})
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    c.post("/v1/auth/signin", json={"email": email, "password": "wrong-password-1"})
    c.post("/v1/auth/forgot", json={"email": email})
    c.post("/v1/auth/forgot", json={"email": "sentinel.guardian@example.test"})
    q = next(iter(c.app.state.cartridges["sat_math"].questions.values()))
    c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": q.id,
                                         "working": "SENTINEL-WORKING-4417 = 9\nAnswer: A"})
    c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_text": "SENTINEL-WORKING-4417 ?",
                                         "working": "SENTINEL-WORKING-4417"})
    c.post("/v1/writing/prompts", headers=h)
    c.get("/v1/me/export", headers=h)
    c.post("/v1/auth/signup", json={"email": email, "password": pw})                  # duplicate address
    c.post("/v1/me/erase", headers=h, json={"password": pw, "confirm": "ERASE MY DATA"})
    assert any(r.name == "prepzy.mail.dev" for r in cap.records), "dev mail should have been logged"
    assert _scan(cap, stream) == []


def test_dev_mail_log_is_scrubbed_in_the_json_stream_and_absent_in_production(logs):
    cap, stream = logs
    from prepzy_check.notifications import Mailer
    Mailer(env={}).send("someone@example.test", "Reset", "open https://app.example/#reset/" + "a1" * 20)
    assert "someone@example.test" not in stream.getvalue() and "a1a1a1a1" not in stream.getvalue()
    n = len(cap.records)
    assert Mailer(env={"PREPZY_ENV": "production"}).send("someone@example.test", "Reset", "link") is False
    new = cap.records[n:]
    assert all(r.name != "prepzy.mail.dev" for r in new)                  # production never writes the message
    assert "someone@example.test" not in " ".join(_raw_text(r) for r in new)
