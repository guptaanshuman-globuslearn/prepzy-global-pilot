"""UX audit A9 (WCAG 2.2.1): extra time for mocks. The clocks are multiplied on the server, the factor travels with the
mock and its results, and only 1.25, 1.5 and 2 are accepted."""
from __future__ import annotations

from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    c = TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"), serve_web=False, db=Store(":memory:")))
    r = c.post("/v1/auth/signup", json={"email": "xt@example.test", "password": "longpass1", "country": "US",
                                        "exam": "sat_math"}).json()
    return c, {"Authorization": "Bearer " + r["token"]}


def test_extra_time_lengthens_the_clock_and_is_reported(tmp_path, monkeypatch):
    c, h = _client(tmp_path, monkeypatch)
    ext = c.post("/v1/mocks", params={"cartridge": "sat_math", "extra_time": 1.5}, headers=h).json()
    assert ext.get("extra_time") == 1.5, ext
    assert ext["section"]["time_left"] >= 35 * 60 * 1.5 - 2          # an SAT Math module is 35 minutes
    c.post(f"/v1/mocks/{ext['id']}/submit-section", headers=h)
    while True:
        v = c.get(f"/v1/mocks/{ext['id']}", headers=h).json()
        if v.get("finished"):
            break
        if v.get("on_break"):
            c.post(f"/v1/mocks/{ext['id']}/start-next", headers=h)
        else:
            c.post(f"/v1/mocks/{ext['id']}/submit-section", headers=h)
    assert c.get(f"/v1/mocks/{ext['id']}/results", headers=h).json()["extra_time"] == 1.5


def test_only_the_allowed_factors_are_accepted(tmp_path, monkeypatch):
    c, h = _client(tmp_path, monkeypatch)
    for bad in (0.5, 3, 1.1):
        assert c.post("/v1/mocks", params={"cartridge": "sat_math", "extra_time": bad}, headers=h).status_code == 422
    assert c.post("/v1/mocks", params={"cartridge": "sat_math", "extra_time": 2}, headers=h).json()["extra_time"] == 2.0
