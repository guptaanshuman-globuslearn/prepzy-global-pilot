"""Small server-side facts the v0.14 app relies on: a late submit is recorded as timed out, and
/v1/me says whether the account has a password (single sign-on accounts do not)."""

import pytest
from fastapi.testclient import TestClient

from prepzy_check import mocks as mocks_mod
from prepzy_check.api import create_app
from prepzy_check.db import Store


@pytest.fixture()
def app(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    client = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    tok = client.post("/v1/auth/signup", json={"email": "t@b.co", "password": "longpass1",
                                                "country": "US", "exam": "sat_math"}).json()["token"]
    return client, {"Authorization": f"Bearer {tok}"}


def _first_section_timed_out(client, h, late):
    m = client.post("/v1/mocks?cartridge=sat_math", headers=h).json()
    assert client.get(f"/v1/mocks/{m['id']}", headers=h).status_code == 200   # opens section 1
    if late:
        # the client's own timer reached 0:00 and it sent the submit; the server's clock agrees
        orig = mocks_mod._secs_since
        mocks_mod._secs_since = lambda *_a, **_k: 10 ** 6
        try:
            r = client.post(f"/v1/mocks/{m['id']}/submit-section", headers=h)
        finally:
            mocks_mod._secs_since = orig
    else:
        r = client.post(f"/v1/mocks/{m['id']}/submit-section", headers=h)
    assert r.status_code == 200
    while not r.json()["finished"]:
        client.post(f"/v1/mocks/{m['id']}/start-next", headers=h)
        r = client.post(f"/v1/mocks/{m['id']}/submit-section", headers=h)
    res = client.get(f"/v1/mocks/{m['id']}/results", headers=h).json()
    return res["sections"][0]["timed_out"]


def test_submit_after_the_server_deadline_is_recorded_as_timed_out(app):
    client, h = app
    assert _first_section_timed_out(client, h, late=True) is True


def test_submit_inside_the_time_is_not_timed_out(app):
    client, h = app
    assert _first_section_timed_out(client, h, late=False) is False


def test_me_reports_has_password(app):
    client, h = app
    assert client.get("/v1/me", headers=h).json()["has_password"] is True
    store = client.app.state.accounts.db
    with store.tx() as c:
        c.execute("UPDATE accounts SET pw_hash='!sso'")
    assert client.get("/v1/me", headers=h).json()["has_password"] is False
