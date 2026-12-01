"""Closed pilot monitor (GET /v1/cms/pilot/students): per-student activity for Owner and Support, audited, refused to
other roles."""
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore


def test_owner_sees_each_pilot_student_and_the_view_is_audited(tmp_path):
    client = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))
    r = client.post("/v1/auth/signup", json={"email": "pilot1@example.test", "password": "CorrectHorse9!",
                                             "birth_year": 1995})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    qid = sorted(client.app.state.cartridges["sat_math"].questions)[0]
    assert client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": qid,
                                                     "working": "x = 1"}).status_code == 200
    _, owner = make_staff(client, "owner", ["sat_math"])
    got = client.get("/v1/cms/pilot/students", headers=owner, params={"days": 7})
    assert got.status_code == 200, got.text
    row = next(s for s in got.json()["students"] if s["email"] == "pilot1@example.test")
    assert row["checks"] == 1 and row["ai_status"] == "allowed" and got.json()["totals"]["students"] >= 1
    assert sum(got.json()["verdicts"].values()) == 1                     # the daily count was kept (migration 0031)
    db0 = client.app.state.student_db
    assert db0.one("SELECT SUM(n) n FROM check_outcomes")["n"] == 1
    db = client.app.state.student_db
    assert db.one("SELECT COUNT(*) n FROM cms_audit WHERE action='pilot_monitor_viewed'")["n"] == 1
    _, writer = make_staff(client, "writer", ["sat_math"])
    assert client.get("/v1/cms/pilot/students", headers=writer).status_code == 403
