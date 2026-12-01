"""Every error the backend can raise has a stable machine-readable code (errors.py)."""

import pytest
from fastapi.testclient import TestClient

from _errscan import raise_sites
from prepzy_check import errors
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore


def test_the_scan_finds_the_backend_raise_sites():
    sites = raise_sites()
    assert len(sites) > 80, "AST scan found too few raise sites; did the source layout change?"
    assert {s["file"] for s in sites} >= {"api.py", "app_routes.py"}


def test_every_raise_site_gets_a_registered_code_that_fits_its_status():
    bad = []
    for s in raise_sites():
        if s["status"] is None:
            continue                       # status computed at run time; covered by the handler fallback
        code = s["code"]
        if code not in errors.CODES or errors.CODES[code] != s["status"]:
            bad.append((s["file"], s["line"], s["status"], code, s.get("detail")))
    assert not bad, f"add a code (errors.CODES + UI table) or fix the classifier for: {bad}"


def test_every_status_the_backend_can_send_has_a_code_even_when_detail_is_unrecognised():
    for status in sorted({s["status"] for s in raise_sites() if s["status"]} | {400, 401, 500}):
        assert errors.classify(status, "wording nobody has seen before") in errors.CODES


# ------------------------------------------------------------------ the bodies on the wire
@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "e" * 32)
    app = create_app(db=Store(":memory:"), serve_web=True,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-errors"))
    return TestClient(app, raise_server_exceptions=False)


def _hdr(client, email="a@example.test", **kw):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!", **kw})
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_error_bodies_carry_code_and_keep_detail(client):
    r = client.get("/v1/me")
    assert r.status_code == 401 and r.json()["code"] == "auth_required"
    assert r.json()["detail"] == "sign in first"
    r = client.post("/v1/auth/signin", json={"email": "nobody@example.test", "password": "x" * 9})
    assert (r.status_code, r.json()["code"]) == (401, "bad_credentials")
    r = client.get("/v1/me", headers={"Authorization": "Bearer forged.1.2.3.4"})
    assert (r.status_code, r.json()["code"]) == (401, "session_expired")
    r = client.get("/v1/notebook")
    assert (r.status_code, r.json()["code"]) == (410, "gone")


def test_validation_errors_get_a_code_and_a_readable_message(client):
    r = client.post("/v1/auth/signin", json={"email": "x"})
    assert r.status_code == 422 and r.json()["code"] == "invalid_input"
    assert "password" in r.json()["message"]
    # v0.14 merge: `detail` is a readable sentence (no input echo, tests/test_robustness.py);
    # the field-level list moved to `errors`.
    assert isinstance(r.json()["detail"], str) and isinstance(r.json()["errors"], list)


def test_quota_errors_say_when_the_allowance_resets(client):
    h = _hdr(client)
    sid = client.post("/v1/practice/sessions", headers=h,
                      json={"cartridge": "sat_math", "mode": "adaptive", "length": 3}).json()["session_id"]
    item = client.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]
    from prepzy_check.billing import FREE_LIMITS
    with client.app.state.student_db.tx() as c:
        c.execute("INSERT INTO usage(student, kind, day, n) SELECT id, 'practice', "
                  "strftime('%Y-%m-%d','now'), ? FROM accounts", (FREE_LIMITS["practice"],))
    r = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                    json={"item_id": item["id"], "response": "A"})
    assert r.status_code == 402 and r.json()["code"] == "quota_exceeded"
    assert r.json()["reset_at"].endswith("+00:00") and "T00:00:00" in r.json()["reset_at"]


def test_rate_limit_errors_carry_retry_after_seconds(client):
    for _ in range(5):
        client.post("/v1/auth/signin", json={"email": "r@example.test", "password": "wrong-password"})
    r = client.post("/v1/auth/signin", json={"email": "r@example.test", "password": "wrong-password"})
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert r.json()["retry_after"] == 900 and r.headers["retry-after"] == "900"


def test_unhandled_errors_become_a_coded_500_without_internals(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "e" * 32)
    app = create_app(db=Store(":memory:"), serve_web=False,
                     store=ProfileStore(tmp_path / "p", b"profile-secret-for-errors"))

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internal path /srv/x")

    r = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert r.status_code == 500 and r.json()["code"] == "server_error"
    assert "secret" not in r.text
