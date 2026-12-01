"""Round 4 (2.1.1): a signed-in student whose accepted Terms / Privacy version is out of date is refused on the
server, on every student route, until they accept again. Only the routes needed to read and accept the documents,
manage age and guardian consent, sign out and exercise data rights stay open (consent.LEGAL_GATE_ALLOW)."""
import re

import pytest
from fastapi.testclient import TestClient

from prepzy_check import consent, errors
from prepzy_check.api import create_app
from prepzy_check.db import Store

PW = "CorrectHorse9!"
CODE = "legal_reaccept_required"

# one route from each protected family (method, path); the gate answers before the body is read
FAMILIES = [
    ("POST", "/v1/practice/sessions"), ("POST", "/v1/practice/sessions/x/answer"), ("GET", "/v1/next-question"),
    ("POST", "/v1/mocks"), ("POST", "/v1/mocks/x/answer"), ("POST", "/v1/check"), ("POST", "/v1/check/photo"),
    ("POST", "/v1/check/photo/preview"), ("POST", "/v1/transcriptions"), ("GET", "/v1/learning/mistakes"),
    ("POST", "/v1/learning/mistakes/x/answer"), ("POST", "/v1/assistant/chat"), ("POST", "/v1/tutor/start"),
    ("POST", "/v1/writing/essays"), ("POST", "/v1/english/score"), ("POST", "/v1/billing/checkout"),
    ("GET", "/v1/notifications"), ("GET", "/v1/goals"), ("GET", "/v1/plan"), ("GET", "/v1/study-plan"),
    ("GET", "/v1/memory"), ("POST", "/v1/custom-tests"), ("POST", "/v1/guided"), ("GET", "/v1/dashboard"),
    ("GET", "/v1/history"), ("POST", "/v1/items/report"), ("PUT", "/v1/notifications/preferences"),
]
# reachable while documents are waiting (status must not be the gate's 403)
ALLOWED = [("GET", "/v1/me"), ("PATCH", "/v1/me"), ("GET", "/v1/flags"), ("GET", "/v1/me/export"),
           ("GET", "/v1/me/consents"), ("GET", "/v1/guardian")]

PINNED_ALLOW = {"/v1/me", "/v1/me/legal", "/v1/me/age", "/v1/me/export", "/v1/me/erase", "/v1/me/consents",
                "/v1/flags", "/v1/guardian", "/v1/guardian/request", "/v1/guardian/revoke"}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "t" * 32)
    monkeypatch.setenv("PREPZY_REQUIRE_TERMS", "1")
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    return TestClient(create_app(serve_web=False, db=Store(":memory:")), raise_server_exceptions=False)


def _signup(c, email, **extra):
    body = {"email": email, "password": PW, "birth_year": 1990, "accept_terms": True, **extra}
    r = c.post("/v1/auth/signup", json=body)
    assert r.status_code == 200, r.text
    return r.json()["student_id"], {"Authorization": f"Bearer {r.json()['token']}"}


def _call(c, method, path, h):
    return c.request(method, path, headers=h, json={})


def _gated(resp):
    return resp.status_code == 403 and resp.json().get("code") == CODE


def _all_routes(app):
    return consent._all_routes(app.routes)


def test_the_code_is_registered():
    assert errors.CODES[CODE] == 403


def test_every_student_route_is_gated_or_explicitly_allowed(client):
    """New routes cannot skip the gate: any /v1/ route taking a student token is gated unless named in the allow-list,
    and the allow-list itself is pinned here (adding to it is a reviewed change)."""
    assert set(consent.LEGAL_GATE_ALLOW) == PINNED_ALLOW
    assert consent.LEGAL_GATE_ALLOW_PREFIXES == ("/v1/auth/", "/v1/cms/", "/v1/admin/", "/v1/billing/webhooks/")
    student = [r for r in _all_routes(client.app) if r.path.startswith("/v1/") and consent.takes_student_token(r)]
    assert len(student) > 60, "route discovery failed"
    gated = {r.path for r in consent.gated_routes(client.app)}
    for r in student:
        allowed = r.path in PINNED_ALLOW or r.path.startswith(consent.LEGAL_GATE_ALLOW_PREFIXES)
        assert (r.path in gated) != allowed, r.path
    # the families named in the brief really are behind the gate
    for p in ("/v1/practice/sessions", "/v1/mocks", "/v1/check", "/v1/check/photo", "/v1/transcriptions",
              "/v1/learning/mistakes", "/v1/assistant/chat", "/v1/tutor/start", "/v1/writing/essays",
              "/v1/billing/checkout", "/v1/notifications", "/v1/goals", "/v1/plan", "/v1/memory",
              "/v1/custom-tests", "/v1/guided"):
        assert p in gated, p


def test_stale_terms_block_every_gated_route_until_accepted(client, monkeypatch):
    sid, h = _signup(client, "stale@example.test")
    for method, path in FAMILIES:                              # current versions: the gate stays out of the way
        assert not _gated(_call(client, method, path, h)), (method, path)
    monkeypatch.setitem(consent.LEGAL_VERSIONS, "terms", "2099-01-01")
    for method, path in FAMILIES:
        r = _call(client, method, path, h)
        assert _gated(r), (method, path, r.status_code, r.text)
        assert r.json()["required"] == ["terms"]
    # every gated route, enumerated from the app, answers with the gate (the middleware matches each one)
    for route in consent.gated_routes(client.app):
        path = re.sub(r"\{[^}]+\}", "1", route.path)
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            assert _gated(_call(client, method, path, h)), (method, route.path)
    for method, path in ALLOWED:
        r = _call(client, method, path, h)
        assert not _gated(r) and r.status_code < 500, (method, path, r.status_code, r.text)
    assert client.get("/v1/me", headers=h).json()["legal"]["required"] == ["terms"]
    # without a session the routes still answer 401, as before
    assert client.get("/v1/history").status_code == 401
    assert client.get("/v1/history", headers={"Authorization": "Bearer forged.1.2.3.4"}).status_code == 401
    # accept: everything works again
    out = client.post("/v1/me/legal", headers=h, json={"accept": ["terms"]})
    assert out.status_code == 200 and out.json()["required"] == []
    for method, path in FAMILIES:
        assert not _gated(_call(client, method, path, h)), (method, path)
    # signing out is never blocked
    monkeypatch.setitem(consent.LEGAL_VERSIONS, "privacy", "2099-01-02")
    assert _gated(client.get("/v1/dashboard", headers=h))
    assert client.post("/v1/auth/logout-all", headers=h).status_code == 200


def test_the_gate_is_off_when_terms_are_not_required(client, monkeypatch):
    _, h = _signup(client, "off@example.test")
    monkeypatch.setitem(consent.LEGAL_VERSIONS, "privacy", "2099-01-01")
    assert _gated(client.get("/v1/dashboard", headers=h))
    monkeypatch.setenv("PREPZY_REQUIRE_TERMS", "0")
    assert not _gated(client.get("/v1/dashboard", headers=h))


def test_an_account_with_no_acceptance_such_as_sso_sign_up_is_asked_first(client):
    """SSO sign-up records no acceptance (the provider's page has no Terms box): the first use asks."""
    sid, h = _signup(client, "sso@example.test")
    with client.app.state.student_db.tx() as conn:
        conn.execute("DELETE FROM legal_acceptance WHERE student=?", (sid,))
    r = client.get("/v1/dashboard", headers=h)
    assert _gated(r) and sorted(r.json()["required"]) == ["privacy", "terms"]
    assert client.get("/v1/me", headers=h).json()["legal"]["required"] == ["terms", "privacy"]
    assert client.post("/v1/me/legal", headers=h, json={"accept": ["terms", "privacy"]}).json()["required"] == []
    assert not _gated(client.get("/v1/dashboard", headers=h))


def test_a_minor_can_still_reach_the_guardian_flow_while_terms_are_stale(client, monkeypatch):
    sid, h = _signup(client, "kid@example.test", birth_year=2011, guardian_email="parent@example.test")
    monkeypatch.setitem(consent.LEGAL_VERSIONS, "terms", "2099-01-01")
    assert _gated(client.get("/v1/dashboard", headers=h))
    assert client.get("/v1/guardian", headers=h).status_code == 200
    r = client.post("/v1/guardian/request", headers=h, json={})
    assert r.status_code == 200 and r.json()["state"] == "pending", r.text
    m = client.app.state.mailer.last(to="parent@example.test", kind="guardian_request")
    token = re.search(r"/#guardian/((?:gc1|gr1)\.[\w.\-]+)", m["body"]).group(1)
    # the guardian has no student session: preview and confirm are never behind the student's gate
    assert client.post("/v1/guardian/preview", json={"token": token}).status_code == 200
    ok = client.post("/v1/guardian/confirm", json={"token": token, "agree": True, "guardian_name": "Parent P"})
    assert ok.status_code == 200 and ok.json() == {"approved": True}
    assert client.get("/v1/guardian", headers=h).json()["state"] == "approved"
    assert client.post("/v1/guardian/revoke", headers=h, json={}).status_code != 403
    assert _gated(client.get("/v1/dashboard", headers=h))              # approval does not stand in for the student
    assert client.post("/v1/me/legal", headers=h, json={"accept": ["terms"]}).json()["required"] == []
    assert not _gated(client.get("/v1/dashboard", headers=h))
