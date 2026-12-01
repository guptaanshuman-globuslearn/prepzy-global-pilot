"""The learning loop through the HTTP API, as the app drives it."""

from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store


def test_journey_from_checker_mistake_to_review_due(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    tok = c.post("/v1/auth/signup", json={"email": "j@b.co", "password": "CorrectHorse9!",
                                           "birth_year": 1995}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    # the jacket question, worked with the classic wrong-base error, checked by the checker
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-psd-001",
                                             "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})
    assert r.status_code == 200 and r.json()["misconception"] == "pct.wrong_base"
    lst = c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()
    m = lst["mistakes"][0]
    assert m["misconception"] == "pct.wrong_base"
    basis = r.json()["first_wrong_step"]["basis"]
    assert m["evidence"] == ("confirmed" if basis in ("proof", "known_trap") else "suspected")
    assert lst["next_action"]["type"] == "remediate"
    carts = c.app.state.cartridges

    def serve_and_answer(hint=False):
        nx = c.post(f"/v1/learning/mistakes/{m['id']}/next", headers=h).json()
        it = nx["item"]
        q = carts["sat_math"].questions.get(it["id"])
        if q is None:
            from prepzy_check.twins import resolve
            q = resolve(carts["sat_math"], it["id"])
        assert "answer" not in it and "traps" not in it                  # key never leaves
        if hint:
            assert c.post(f"/v1/learning/mistakes/{m['id']}/hint", headers=h,
                          json={"item_id": it["id"]}).json()["level"] == 1
        return c.post(f"/v1/learning/mistakes/{m['id']}/answer", headers=h,
                      json={"item_id": it["id"], "response": sorted(q.correct_choices)[0]}).json()

    assert serve_and_answer(hint=True)["counted"] is False               # hinted: not evidence
    assert serve_and_answer()["mistake"]["streak"] == 1
    out = serve_and_answer()
    assert out["mistake"]["state"] == "review_due"                      # not mastered
    nx = c.post(f"/v1/learning/mistakes/{m['id']}/next", headers=h).json()
    assert nx["item"] is None and nx["mistake"]["next_step"]["action"] == "wait"
    detail = c.get(f"/v1/learning/mistakes/{m['id']}", headers=h).json()
    assert [e["kind"] for e in detail["timeline"]][:2] == ["attempt:check", "diagnosis"]
    other = c.post("/v1/auth/signup", json={"email": "o@b.co", "password": "CorrectHorse9!",
                                             "birth_year": 1995}).json()["token"]
    assert c.get(f"/v1/learning/mistakes/{m['id']}",
                 headers={"Authorization": f"Bearer {other}"}).status_code == 404
