"""v0.22.1: one-click staff sign-in for development and test servers (PREPZY_CMS_DEV_LOGIN=1), never production."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from prepzy_check.config import check
from prepzy_check.db import Store

H = {"X-CMS": "1"}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    from prepzy_check.api import create_app
    return TestClient(create_app(db=Store(":memory:")), base_url="https://testserver")


def test_off_by_default(client, monkeypatch):
    monkeypatch.delenv("PREPZY_CMS_DEV_LOGIN", raising=False)
    assert client.get("/v1/cms/auth/dev").json() == {"enabled": False, "roles": []}
    assert client.post("/v1/cms/auth/dev-sign-in", headers=H, json={"role": "admin"}).status_code == 404


@pytest.mark.parametrize("role", ["admin", "approver", "reviewer", "writer"])
def test_signs_in_as_a_demo_member_of_each_role(client, monkeypatch, role):
    monkeypatch.setenv("PREPZY_CMS_DEV_LOGIN", "1")
    monkeypatch.setenv("PREPZY_ENV", "development")
    assert role in client.get("/v1/cms/auth/dev").json()["roles"]
    r = client.post("/v1/cms/auth/dev-sign-in", headers=H, json={"role": role})
    assert r.status_code == 200, r.text
    assert r.json()["staff"]["role"] == role
    me = client.get("/v1/cms/me")
    assert me.status_code == 200 and me.json()["staff"]["email"] == f"demo-{role}@prepzy.test"
    again = client.post("/v1/cms/auth/dev-sign-in", headers=H, json={"role": role})   # reuses the account
    assert again.json()["staff"]["id"] == r.json()["staff"]["id"]


def test_needs_the_cms_header_and_a_real_role(client, monkeypatch):
    monkeypatch.setenv("PREPZY_CMS_DEV_LOGIN", "1")
    assert client.post("/v1/cms/auth/dev-sign-in", json={"role": "admin"}).status_code == 403
    assert client.post("/v1/cms/auth/dev-sign-in", headers=H, json={"role": "superuser"}).status_code == 422


def test_never_in_production(client, monkeypatch):
    monkeypatch.setenv("PREPZY_CMS_DEV_LOGIN", "1")
    monkeypatch.setenv("PREPZY_ENV", "production")
    assert client.get("/v1/cms/auth/dev").json()["enabled"] is False
    assert client.post("/v1/cms/auth/dev-sign-in", headers=H, json={"role": "admin"}).status_code == 404
    errors, _ = check({"PREPZY_ENV": "production", "PREPZY_CMS_DEV_LOGIN": "1"})
    assert any("PREPZY_CMS_DEV_LOGIN" in e for e in errors)
