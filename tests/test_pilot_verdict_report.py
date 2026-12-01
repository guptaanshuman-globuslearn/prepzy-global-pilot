"""Freeze brief M4: "this verdict looks wrong" stores the student's own recorded check, and staff see it."""
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore


def test_a_student_reports_a_verdict_and_staff_see_the_judged_working(tmp_path):
    client = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))
    r = client.post("/v1/auth/signup", json={"email": "vr@example.test", "password": "CorrectHorse9!", "birth_year": 1990})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    qid = sorted(client.app.state.cartridges["sat_math"].questions)[0]
    chk = client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": qid,
                                                    "working": "3x = 15\nx = 5"}).json()
    rep = client.post("/v1/check/report", headers=h, json={"check_id": chk["check_id"], "note": "line 2 is right"})
    assert rep.status_code == 200 and rep.json()["reported"]
    assert client.post("/v1/check/report", headers=h, json={"check_id": "0" * 12}).status_code == 404
    other = client.post("/v1/auth/signup", json={"email": "o@example.test", "password": "CorrectHorse9!",
                                                 "birth_year": 1990}).json()["token"]
    assert client.post("/v1/check/report", headers={"Authorization": "Bearer " + other},
                       json={"check_id": chk["check_id"]}).status_code == 404        # someone else's check: not found
    _, owner = make_staff(client, "owner", ["sat_math"])
    rows = client.get("/v1/cms/pilot/verdict-reports", headers=owner).json()["reports"]
    assert len(rows) == 1 and rows[0]["working"] == "3x = 15\nx = 5" and rows[0]["verdict"] == chk["verdict"]
    assert rows[0]["note"] == "line 2 is right" and rows[0]["input_mode"] == "typed"
    mon = client.get("/v1/cms/pilot/students", headers=owner).json()
    assert next(s for s in mon["students"] if s["email"] == "vr@example.test")["verdict_reports"] == 1
