"""Pilot smoke test finding 22: a mistake proven on a question outside the bank is held ("take another look"), and
the text shown with it must not give the corrected value."""
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore


def test_a_held_off_bank_result_does_not_state_the_corrected_value(tmp_path):
    client = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                   db=Store(":memory:")))
    r = client.post("/v1/auth/signup", json={"email": "a@example.test", "password": "CorrectHorse9!", "birth_year": 1990})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    res = client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_text": "Use the student's notes from class to find the value of x.",
                                                    "working": "2^(x+1) = 32\n2^(x+1) = 2^5\nx + 1 = 5\nx = 5"}).json()
    assert res["verdict"] == "needs_review", res["decision_trace"]     # no key: held, never released as a verdict
    shown = " ".join(str(x) for x in ((res.get("first_wrong_step") or {}).get("reason"),
                                      (res.get("first_wrong_step") or {}).get("hint"), res.get("headline")))
    assert "x = 4" not in shown and "x=4" not in shown, shown
    step = res["first_wrong_step"]
    assert step is not None and step["basis"] == "look_again"
    assert step["reason"].startswith("Compare this line with the line before it") and not step.get("hint")
