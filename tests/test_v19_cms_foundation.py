"""CMS foundation: roles, scope, two-person rule, staff session gate (docs/48)."""

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.cms_roles import PERMISSIONS, ROLES, Staff, two_person_ok, validate_role
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import PASSWORD, make_staff


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def test_role_matrix_and_scope():
    w = Staff("s1", "w@x", "", "writer", ("sat_math",))
    a = Staff("s2", "a@x", "", "admin", ("*",))
    assert w.can("content.draft", "sat_math") and not w.can("content.draft", "lsat")
    assert not w.can("content.approve", "sat_math") and not w.can("staff.manage")
    assert a.can("staff.manage") and a.can("content.approve", "lsat")
    assert all(set(r) <= set(ROLES) for r in PERMISSIONS.values())
    assert not two_person_ok("s1", "s1") and two_person_ok("s2", "s1")


def test_validate_role_rejects_unknown_cartridges_and_empty_scope():
    with pytest.raises(ValueError):
        validate_role("writer", [], {"sat_math"})
    with pytest.raises(ValueError):
        validate_role("writer", ["nope"], {"sat_math"})
    with pytest.raises(ValueError):
        validate_role("superuser", ["sat_math"], {"sat_math"})
    assert validate_role("admin", [], set()) == ("admin", ("*",))


def test_session_gate_and_cookie_csrf(client):
    staff, h = make_staff(client, "reviewer")
    assert client.get("/v1/cms/me").status_code == 401
    me = client.get("/v1/cms/me", headers=h).json()["staff"]
    assert me["role"] == "reviewer" and "content.approve" not in me["permissions"]
    r = client.post("/v1/cms/auth/sign-in", json={"email": staff.email, "password": "wrong-password-x"})
    assert r.status_code == 401
    r = client.post("/v1/cms/auth/sign-in", json={"email": staff.email, "password": PASSWORD})
    assert r.status_code == 200 and r.json()["stage"] == "enroll"      # second factor next (docs/48)
    assert "token" not in r.json() and "prepzy_staff=" in r.headers["set-cookie"]
    # cookie-authenticated change without the X-CMS header is refused
    client.cookies.set("prepzy_staff", client.app.state.cms.auth._open_session(staff.id, stage="full"))
    assert client.post("/v1/cms/auth/sign-out").status_code == 403
    assert client.post("/v1/cms/auth/sign-out", headers={"X-CMS": "1"}).status_code == 200
    assert client.get("/v1/cms/me").status_code == 401
