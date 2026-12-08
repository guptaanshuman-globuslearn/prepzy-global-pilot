"""Per-exam goals and the coach read model (coach.py): the plan, the mistake library and Find my mistake / practice /
mocks feeding the same record."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store


def _client(monkeypatch, exam="sat_math"):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "y" * 32)
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    tok = c.post("/v1/auth/signup", json={"email": "coach@b.co", "password": "longpass1",
                                          "country": "IN", "exam": exam}).json()["token"]
    return c, {"Authorization": f"Bearer {tok}"}


def test_a_goal_belongs_to_one_exam_and_switching_exam_never_borrows_its_date(monkeypatch):
    c, h = _client(monkeypatch)
    sat_day = (date.today() + timedelta(days=164)).isoformat()
    assert c.put("/v1/goals", headers=h, json={"exam": "sat", "target": 700, "test_date": sat_day,
                                               "hours_per_week": 6}).status_code == 200
    g = c.get("/v1/goals", headers=h).json()
    assert g["exam"] == "sat" and g["current"]["test_date"] == sat_day
    plan = c.get("/v1/study-plan", headers=h).json()
    assert plan["exam_id"] == "sat" and plan["days_to_test"] == 164

    # the student switches to GRE: no GRE goal yet, so no date, and the plan asks for one
    assert c.patch("/v1/me", headers=h, json={"exam": "gre_quant"}).status_code == 200
    g = c.get("/v1/goals", headers=h).json()
    assert g["exam"] == "gre" and g["current"] is None and g["by_exam"]["sat"]["test_date"] == sat_day
    plan = c.get("/v1/study-plan", headers=h).json()
    assert plan["needs_goal"] is True and plan["exam_id"] == "gre" and "GRE" in plan["message"]

    gre_day = (date.today() + timedelta(days=40)).isoformat()
    assert c.put("/v1/goals", headers=h, json={"exam": "gre", "target": 160, "test_date": gre_day,
                                               "hours_per_week": 8}).status_code == 200
    assert c.get("/v1/study-plan", headers=h).json()["days_to_test"] == 40
    # and back to SAT: its own date is still there
    c.patch("/v1/me", headers=h, json={"exam": "sat_math"})
    assert c.get("/v1/study-plan", headers=h).json()["days_to_test"] == 164
    assert c.get("/v1/study-plan?exam=gre_quant", headers=h).json()["days_to_test"] == 40


def test_a_wrong_practice_answer_lands_in_the_library_and_steers_the_plan(monkeypatch):
    c, h = _client(monkeypatch)
    day = (date.today() + timedelta(days=60)).isoformat()
    c.put("/v1/goals", headers=h, json={"exam": "sat", "target": 700, "test_date": day, "hours_per_week": 7})
    sid = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "mode": "adaptive",
                                                           "length": 3}).json()["session_id"]
    item = c.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]
    wrong = "Z" if item.get("choices") else "-98765"
    r = c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": item["id"], "response": wrong})
    assert r.status_code == 200 and r.json()["correct"] is False

    lib = c.get("/v1/coach/library?cartridge=sat_math", headers=h).json()
    assert lib["analytics"]["totals"]["open"] == 1
    m = lib["mistakes"][0]
    assert m["origin"] == "Practice" and m["found_in"] == {"Practice": 1} and m["open"] is True
    assert m["skill"] == item["skill"]
    assert {"source": "Practice", "count": 1} in lib["analytics"]["by_source"]

    plan = c.get("/v1/coach/plan?cartridge=sat_math", headers=h).json()
    assert plan["daily_minutes"] == 60 and plan["mistakes"]["open"] == 1
    top = next((f for f in plan["focus"] if f["skill"] == item["skill"]), None)
    assert top is not None, "an open mistake pulls its skill into the focus list"
    assert any("open mistake pattern" in w for w in top["why"])
    steps = [p["step"] for p in top["path"]]
    assert steps[-2:] == ["practise", "check"] and "fix" in steps
    assert all(w["why"] for w in plan["weeks"])
    assert plan["mistakes_due"] and plan["mistakes_due"][0]["id"] == m["id"]
    assert c.get("/v1/coach/plan?cartridge=nope", headers=h).status_code == 404


def test_a_typed_check_on_a_question_not_in_the_bank_reaches_the_library(monkeypatch):
    """An extracted question gets an id ("x-...") that is not a bank item; its check used to leave no evidence at all."""
    c, h = _client(monkeypatch)
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_text": "Solve 3x + 5 = 20",
                                             "working": "3x = 20 + 5\nx = 25/3"})
    assert r.status_code == 200 and r.json()["verdict"] == "incorrect"
    checks = c.get("/v1/coach/library?cartridge=sat_math", headers=h).json()["checks"]
    assert len(checks) == 1 and checks[0]["right"] is False and checks[0]["wrong_line"] == 1
    assert "3x + 5 = 20" in (checks[0]["question"] or "")
