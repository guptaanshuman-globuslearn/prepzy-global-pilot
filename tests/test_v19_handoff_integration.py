"""v0.19: Prepzy Check, the "Talk it through" handoff and the doubt solver stay connected.

  * the two constants the app needs live in the installed package (prepzy_check.handoff) and must equal the
    receiving side's (doubt_solver_app/handoff_adapter.py);
  * the app imports with only src/ on the path (an installed wheel has no doubt_solver_app folder beside it);
  * both payloads the app builds (a checked working, a wrong practice answer) are accepted by the adapter.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from doubt_solver_app import handoff_adapter
from prepzy_check import handoff
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

ROOT = Path(__file__).resolve().parents[1]


def test_contract_constants_are_the_same_on_both_sides():
    assert handoff.CONTRACT == handoff_adapter.CONTRACT
    assert set(handoff.EXAM_CLASSES) == set(handoff_adapter.EXAM_CLASSES)


def test_app_routes_do_not_import_the_doubt_solver_at_import_time():
    src = (ROOT / "src" / "prepzy_check" / "app_routes.py").read_text(encoding="utf-8")
    assert "from doubt_solver_app" not in src and "import doubt_solver_app" not in src


def test_the_app_starts_from_another_directory_with_only_src_on_the_path(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(PYTHONPATH=str(ROOT / "src"), PREPZY_AUTH_SECRET="s" * 32, PREPZY_DB=str(tmp_path / "a.db"),
               PROFILE_DIR=str(tmp_path / "profiles"))
    code = ("import sys; from prepzy_check.api import app, _exam_tutor; "
            "from prepzy_check import handoff; "
            "t = _exam_tutor(type('L', (), {'name': 'x', 'model': 'm', 'complete_json': lambda self, **k: None})()); "
            "print('ok', handoff.CONTRACT, type(t).__name__)")
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True,
                         timeout=180)
    assert out.returncode == 0, out.stderr[-2000:]
    # a checkout: the tutor is found beside src/ even though the repository root was not on the path
    assert "ok prepzy.doubt_solver.handoff/1 ExamTutor" in out.stdout


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "h" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    c = TestClient(create_app(serve_web=False, db=Store(":memory:"),
                              store=ProfileStore(tmp_path / "p", b"profile-secret-for-handoff-tests")))
    r = c.post("/v1/auth/signup", json={"email": "handoff19@b.co", "password": "longpass1", "country": "US",
                                        "birth_year": 1990}).json()
    return c, {"Authorization": "Bearer " + r["token"]}


def test_a_checked_working_handoff_is_accepted_by_the_doubt_solver_adapter(client):
    c, h = client
    r = c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-alg-001",
                                             "working": "3x + 5 = 20\n3x = 25\nx = 25/3\nAnswer: C"}).json()
    assert r["verdict"] == "incorrect"
    payload = r["doubt_solver"]["payload"]
    state = handoff_adapter.to_state(payload)
    assert state["class_name"] in handoff.EXAM_CLASSES and state["solution"] and state["correct_answer"]
    assert state["llm_responses"][0].startswith("Line 2 is where it goes wrong")


@pytest.mark.parametrize("cartridge", ["sat_math", "act_math", "gre_quant", "gmat_quant"])
def test_a_wrong_practice_answer_builds_a_handoff_the_adapter_accepts(client, cartridge):
    """The payload /v1/tutor/start builds (app_routes.verified_handoff), via its test seam."""
    c, h = client
    s = c.post("/v1/practice/sessions", headers=h, json={"cartridge": cartridge, "mode": "adaptive", "length": 3})
    assert s.status_code == 200, s.text
    sid = s.json()["session_id"]
    attempt = None
    for _ in range(3):
        nxt = c.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()
        item = nxt.get("item")
        if not item:
            break
        wrong = "Z" if item.get("choices") else "-98765.4321"
        g = c.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                   json={"item_id": item["id"], "response": wrong, "seconds": 5}).json()
        if not g.get("correct") and g.get("attempt_id"):
            attempt = g["attempt_id"]
            break
    assert attempt, "expected a wrong attempt"
    payload = c.app.state.verified_handoff(c.get("/v1/me", headers=h).json()["id"], attempt)
    state = handoff_adapter.to_state(payload)
    assert payload["contract"] == handoff.CONTRACT and state["class_name"] in handoff.EXAM_CLASSES
    assert state["solution"] and state["reference_solution"] and state["correct_answer"]
    assert state["llm_responses"][0].startswith("Let's start from the choice you made")
