"""Health probes, Prometheus metrics, request ids and structured logs (observability.py)."""

import asyncio
import io
import json
import logging
import time

import pytest
from fastapi.testclient import TestClient

from prepzy_check import observability as O
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

TOKEN = "metrics-token-" + "k" * 20


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    monkeypatch.setenv("PREPZY_METRICS_TOKEN", TOKEN)
    O.METRICS.__init__()                                   # fresh counters per test
    return create_app(db=Store(":memory:"), store=ProfileStore(tmp_path / "p", b"profile-secret-for-observe-1"))


# ------------------------------------------------------------------------------------ probes
def test_healthz_is_pure_liveness_and_never_touches_the_database(app, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("liveness must not query the database")
    monkeypatch.setattr(app.state.student_db, "one", boom)
    monkeypatch.setattr(app.state.student_db, "all", boom)
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.headers["cache-control"] == "no-store"


def test_readyz_is_ready_with_lifespan_and_names_the_failing_check(app, monkeypatch):
    with TestClient(app) as c:
        r = c.get("/readyz")
        assert r.status_code == 200
        assert r.json() == {"status": "ready", "checks": {"database": True, "schema": True, "retention": True}}
        monkeypatch.setattr(app.state.student_db, "ping", lambda: False)
        r = c.get("/readyz")
        assert r.status_code == 503 and r.json()["checks"]["database"] == {"ok": False, "reason": "database not reachable"}
        assert "schema" not in r.json()["checks"]                       # nothing else queried without a database


def test_readyz_is_not_ready_before_the_retention_task_exists(app):
    r = TestClient(app).get("/readyz")                                  # no lifespan: the loop never started
    assert r.status_code == 503
    assert r.json()["checks"]["retention"]["reason"] == "retention task not started"


def test_readyz_notices_a_stalled_or_dead_retention_task(app):
    with TestClient(app) as c:
        assert c.get("/readyz").status_code == 200
        O.METRICS.retention_last_run = time.time() - 10_000              # no purge for hours: stalled
        r = c.get("/readyz")
        assert r.status_code == 503 and "not completed recently" in r.json()["checks"]["retention"]["reason"]
        O.METRICS.retention_last_run = time.time()
        app.state.retention_task.cancel()
        for _ in range(50):                    # the cancel lands on the event loop; poll, don't guess
            r = c.get("/readyz")
            if r.status_code == 503:
                break
            time.sleep(0.1)
        assert r.status_code == 503 and "stopped" in r.json()["checks"]["retention"]["reason"]


def test_readyz_fails_while_a_migration_is_pending(app):
    with TestClient(app) as c:
        with app.state.student_db.tx() as conn:
            conn.execute("DELETE FROM schema_migrations WHERE version='0002'")
        app.state._migrations_ok = None                                  # drop the 30 s cache
        r = c.get("/readyz")
        assert r.status_code == 503 and "pending migrations ['0002']" in r.json()["checks"]["schema"]["reason"]


def test_probe_answers_carry_no_secrets(app):
    with TestClient(app) as c:
        text = c.get("/readyz").text + c.get("/healthz").text
    for needle in ("postgresql://", "password", "secret", TOKEN):
        assert needle not in text.lower()


# ------------------------------------------------------------------------------------ metrics
def test_metrics_need_the_token_and_404_when_none_is_configured(app, monkeypatch, tmp_path):
    c = TestClient(app)
    assert c.get("/metrics").status_code == 401
    assert c.get("/metrics", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert c.get("/metrics", headers={"Authorization": TOKEN}).status_code == 401           # scheme required
    assert c.get("/metrics", headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 200
    assert c.get("/metrics").headers["www-authenticate"].startswith("Bearer")
    monkeypatch.delenv("PREPZY_METRICS_TOKEN")
    app2 = create_app(db=Store(":memory:"), serve_web=False,
                      store=ProfileStore(tmp_path / "p2", b"profile-secret-for-observe-2"))
    assert TestClient(app2).get("/metrics", headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 404


def _metrics(c):
    return c.get("/metrics", headers={"Authorization": f"Bearer {TOKEN}"}).text


def test_request_counts_latency_and_route_templates_not_raw_paths(app):
    c = TestClient(app)
    c.get("/v1/cartridges")
    c.get("/v1/cartridges/sat_math/questions")
    c.get("/v1/cartridges/gre_quant/questions")
    for i in range(5):
        c.get(f"/random-scanner-path-{i}")                               # bots probing: one label, not five
    text = _metrics(c)
    assert 'prepzy_http_requests_total{method="GET",route="/v1/cartridges",status="200"} 1' in text
    assert 'route="/v1/cartridges/{cartridge_id}/questions",status="200"} 2' in text
    assert 'route="unmatched",status="404"} 5' in text
    assert "sat_math" not in text and "random-scanner" not in text
    assert 'prepzy_http_request_duration_seconds_bucket{route="/v1/cartridges",le="+Inf"} 1' in text
    assert 'prepzy_http_request_duration_seconds_count{route="/v1/cartridges"} 1' in text
    assert "prepzy_http_request_duration_seconds_sum" in text and 'prepzy_build_info{release="' in text


def test_verdict_counts_and_abstention_rate(app):
    for v, n in (("correct", 6), ("incorrect", 3), ("needs_review", 1), ("confirm_reading", 4), ("no_answer", 2),
                 ("weird made-up label", 1)):
        for _ in range(n):
            O.METRICS.observe_verdict(O.normalise_verdict(v))
    text = _metrics(TestClient(app))
    assert 'prepzy_verdicts_total{verdict="correct"} 6' in text
    assert 'prepzy_verdicts_total{verdict="other"} 1' in text           # free-form text never becomes a label
    # needs_review / (correct + incorrect + needs_review) = 1 / 10; input problems are not judgements
    assert "prepzy_abstention_ratio 0.100000" in text
    assert O.METRICS.abstention_rate() == pytest.approx(0.1)


def test_abstention_ratio_is_absent_until_there_is_evidence(app):
    lines = [l for l in _metrics(TestClient(app)).splitlines() if not l.startswith("#")]
    assert not [l for l in lines if l.startswith("prepzy_abstention_ratio")]
    assert O.METRICS.abstention_rate() is None


def test_real_checks_are_counted_by_verdict(app):
    c = TestClient(app)
    token = c.post("/v1/auth/signup", json={"email": "m@example.test", "password": "long-enough-pass-1",
                                            "birth_year": 1990}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    q = next(iter(app.state.cartridges["sat_math"].questions.values()))
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": q.id, "working": "x = 1\nAnswer: A"})
    assert r.status_code == 200
    assert f'prepzy_verdicts_total{{verdict="{r.json()["verdict"]}"}} 1' in _metrics(c)


def test_ready_gauges_and_retention_heartbeat_are_exposed(app):
    with TestClient(app) as c:
        time.sleep(0.3)
        text = _metrics(c)
    assert 'prepzy_ready{check="database"} 1' in text and 'prepzy_ready{check="retention"} 1' in text
    assert "prepzy_retention_last_run_timestamp_seconds " in text


# ------------------------------------------------------------------------------------ request id and logs
def _json_logging():
    buf = io.StringIO()
    O.configure_logging({"PREPZY_LOG_FORMAT": "json"}, stream=buf)
    return buf


def test_request_id_is_echoed_or_generated_and_appears_in_the_access_log(app):
    buf = _json_logging()
    try:
        c = TestClient(app)
        ok = c.get("/v1/cartridges", headers={"X-Request-ID": "trace-1234567890"})
        assert ok.headers["x-request-id"] == "trace-1234567890"
        bad = c.get("/v1/cartridges", headers={"X-Request-ID": "bad id with spaces and <script>"})
        assert bad.headers["x-request-id"] != "bad id with spaces and <script>" and len(bad.headers["x-request-id"]) == 32
        lines = [json.loads(l) for l in buf.getvalue().splitlines() if '"prepzy.access"' in l]
        assert lines[0]["request_id"] == "trace-1234567890" and lines[1]["request_id"] == bad.headers["x-request-id"]
        assert lines[0]["method"] == "GET" and lines[0]["route"] == "/v1/cartridges" and lines[0]["status"] == 200
        assert isinstance(lines[0]["duration_ms"], float) and lines[0]["logger"] == "prepzy.access"
        assert {"ts", "level", "logger", "msg", "request_id"} <= set(lines[0])
    finally:
        O.configure_logging({})


def test_access_log_uses_the_route_template_so_link_tokens_never_reach_it(app):
    buf = _json_logging()
    try:
        TestClient(app).get("/v1/guardian/preview", params={"token": "SECRETLINKTOKEN" + "a" * 30})
        out = buf.getvalue()
        assert "SECRETLINKTOKEN" not in out                      # not in the access record, nor anywhere else
        assert "token=" not in out.replace("token=[redacted]", "")
        assert '"route": "/v1/guardian/preview"' in out
    finally:
        O.configure_logging({})


def test_unhandled_errors_log_the_stack_but_not_the_exception_message(app, monkeypatch):
    buf = _json_logging()
    try:
        def explode(*a, **k):
            raise ValueError("student typed: my secret working 12345 sentinel@example.test")
        monkeypatch.setattr(app.state.checker, "check", explode)
        c = TestClient(app, raise_server_exceptions=False)
        token = c.post("/v1/auth/signup", json={"email": "e@example.test", "password": "long-enough-pass-1",
                                                "birth_year": 1990}).json()["token"]
        r = c.post("/v1/check", headers={"Authorization": f"Bearer {token}"},
                   json={"cartridge": "sat_math", "working": "x"})
        assert r.status_code in (422, 500)
        out = buf.getvalue()
        assert "sentinel@example.test" not in out and "12345" not in out
        crash = [json.loads(l) for l in out.splitlines() if '"prepzy.api"' in l]
        if r.status_code == 500:
            assert crash and crash[0]["exc_type"] == "ValueError" and crash[0]["stack"]
    finally:
        O.configure_logging({})


# ------------------------------------------------------------------------------------ scrubbing
@pytest.mark.parametrize("raw,gone", [
    ("sent to jane.doe+tag@school.example.edu ok", "jane.doe"),
    ("Authorization: Bearer abcdefghijklmnop12345", "abcdefghijklmnop12345"),
    ("token s_0123456789abcdef.1794235861.0.3c681333e2ff5196e978f057.f848ea37bbfec13da24b681ff5436495", "3c681333e2ff"),
    ("jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.sig_value_here", "eyJhbGci"),
    ("GET /x?token=abc123def&page=2", "abc123def"),
    ("link https://app.example/#verify/0123456789abcdef0123456789abcdef", "0123456789abcdef0123456789abcdef"),
    ("link https://app.example/reset#pr1.short.tok", "pr1.short"),
    ("link https://app.example/guardian#gc1.ab.cd", "gc1.ab"),
    ("back to /signin#sso/abc123", "abc123"),
    ("callback?code=4/0AX4XfWh&state=zzz", "4/0AX4"),
])
def test_scrub_removes_identifiers_and_credentials(raw, gone):
    assert gone not in O.scrub(raw)


def test_scrub_keeps_ordinary_text_readable():
    s = "retention purge: {'notifications': 3} on /v1/cartridges in 12.5ms"
    assert O.scrub(s) == s


def test_json_formatter_scrubs_extras_and_never_prints_exception_messages():
    f = O.JsonFormatter()
    rec = logging.LogRecord("x", logging.ERROR, __file__, 1, "failed for %s", ("a.b@c.dd",), None)
    rec.reason = "contact z@y.xx"
    try:
        raise RuntimeError("secret detail p@q.rr")
    except RuntimeError:
        import sys
        rec.exc_info = sys.exc_info()
    out = json.loads(f.format(rec))
    assert out["msg"] == "failed for [email]" and out["reason"] == "contact [email]"
    assert out["exc_type"] == "RuntimeError" and "secret detail" not in json.dumps(out)


def test_configure_logging_switches_formats_and_silences_uvicorn_access():
    buf = io.StringIO()
    O.configure_logging({"PREPZY_ENV": "production"}, stream=buf)
    logging.getLogger("t").warning("hello")
    assert json.loads(buf.getvalue().splitlines()[-1])["msg"] == "hello"
    buf2 = io.StringIO()
    O.configure_logging({}, stream=buf2)
    logging.getLogger("t").warning("hello")
    assert "WARNING" in buf2.getvalue() and not buf2.getvalue().startswith("{")
    assert logging.getLogger("uvicorn.access").disabled
    O.configure_logging({})
