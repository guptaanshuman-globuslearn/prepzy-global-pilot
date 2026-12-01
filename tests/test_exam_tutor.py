from __future__ import annotations

import ast
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from doubt_solver_app.exam_tutor import ExamTutor
from doubt_solver_app.solution_guard import guard_tutor_reply
from prepzy_check.api import create_app
from prepzy_check.billing import Billing
from prepzy_check.db import Store
from prepzy_check.plugins import ScriptedLLM


def _verified_payload():
    return {
        "contract": "prepzy.doubt_solver.handoff/1", "exam": "SAT",
        "question": "A club has 12 members. Three are absent. How many are present?",
        "choices": {"A": "8", "B": "9", "C": "10", "D": "11"},
        "student_answer": "C", "correct_answer": "B (9)", "answer_key": "B (9)",
        "misconception": "counting.error", "misconception_name": "Counting slip",
        "first_wrong_step": {"line_number": 1, "basis": "answer_choice", "reason": "The subtraction was miscounted."},
        "corrected_step": "12 - 3 = 9.",
        "reference_solution": ["Start with 12 members.", "Subtract the 3 who are absent.", "12 - 3 = 9, so option B is correct."],
        "student_lines": ["Selected answer: C"],
    }


def test_guard_rejects_wrong_final_answer_and_unsupported_numbers():
    payload = _verified_payload()
    message, accepted, reason = guard_tutor_reply(payload, "The correct answer is C. There are 15 present.", "C")
    assert not accepted and reason == "final_answer_mismatch"
    assert "verified answer is B (9)" in message
    assert guard_tutor_reply(payload, "The correct answer is 9.", "9")[1] is True
    message, accepted, reason = guard_tutor_reply(payload, "Subtract 4 from 12 to get 8.")
    assert not accepted and reason.startswith("unsupported_number:")
    assert "verified answer is B (9)" in message


def test_guard_checks_letter_claims_word_numbers_and_arithmetic_even_when_tokens_are_known():
    payload = _verified_payload()
    assert guard_tutor_reply(payload, "The answer is option C.")[1:] == (False, "answer_claim_mismatch")
    assert guard_tutor_reply(payload, "The answer is nine.")[1:] == (True, "verified")
    assert guard_tutor_reply(payload, "The answer is eight.")[1:] == (False, "answer_claim_mismatch")
    assert guard_tutor_reply(payload, "Try one step first.")[1:] == (True, "verified")
    # All literals occur in the reference solution, but the equation is still false.
    assert guard_tutor_reply(payload, "12 / 3 = 3.")[1:] == (False, "incorrect_numeric_equation")


def test_guard_handles_multi_select_answer_keys():
    payload = _verified_payload()
    payload["correct_answer"] = "E, F"
    payload["answer_key"] = "E, F"
    assert guard_tutor_reply(payload, "The answer is E and F.")[1:] == (True, "verified")
    assert guard_tutor_reply(payload, "The answer is E and C.")[1:] == (False, "answer_claim_mismatch")


def test_exam_tutor_has_no_retrieval_or_solver_import_path():
    source = (Path(__file__).parents[1] / "doubt_solver_app" / "exam_tutor.py").read_text()
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    blocked = ("pinecone", "librarian", "retrieval", "graph", "solver_agent", "agents")
    assert not any(any(term in name.casefold() for term in blocked) for name in imported)


def test_provider_failure_returns_static_verified_solution_without_claiming_usage():
    payload = _verified_payload()

    class BrokenProvider:
        name = "offline"
        model = "test"
        def complete_json(self, **kwargs):
            raise RuntimeError("provider unavailable")

    result = ExamTutor(BrokenProvider()).respond(payload, "Please explain it.")
    assert result["guarded"] is True
    assert result["guard_reason"] == "provider_error"
    assert result["input_tokens"] == 0 and result["output_tokens"] == 0
    assert "12 - 3 = 9" in result["message"]


def test_guard_accepts_socratic_message_without_answer_claim():
    payload = _verified_payload()
    message, accepted, reason = guard_tutor_reply(
        payload, "Let's look at the relationship between the total and the absent members. Which operation would represent that?"
    )
    assert accepted and reason == "verified" and "relationship" in message


def _activate_paid(db: Store, student: str):
    until = (datetime.now(timezone.utc) + timedelta(days=10)).isoformat()
    with db.tx() as c:
        c.execute("INSERT INTO subscriptions(student, plan, status, current_period_end) "
                   "VALUES (?,?,?,?)", (student, "pass_month", "active", until))


def _wrong_attempt(client: TestClient, headers: dict[str, str], db: Store) -> int:
    app = client.app
    cart = app.state.cartridges["sat_math"]
    q = next(q for q in cart.questions.values() if q.traps and q.choices)
    session = client.post("/v1/practice/sessions", headers=headers,
                          json={"cartridge": "sat_math", "length": 1}).json()
    sid = session["session_id"]
    with db.tx() as conn:
        conn.execute("UPDATE sessions SET items=? WHERE id=?", (json.dumps([q.id]), sid))
    item = client.get(f"/v1/practice/sessions/{sid}/next", headers=headers).json()["item"]
    trap = q.traps[0]
    response = str(trap.answer)
    result = client.post(f"/v1/practice/sessions/{sid}/answer", headers=headers,
                         json={"item_id": item["id"], "response": response}).json()
    assert not result["correct"] and result["attempt_id"] > 0
    return result["attempt_id"]


def _wrong_attempt_for_cartridge(client: TestClient, headers: dict[str, str],
                                 db: Store, cartridge_id: str) -> int:
    cart = client.app.state.cartridges[cartridge_id]
    q = next(q for q in cart.questions.values()
             if q.answer_format in {"multiple_choice_one", "multiple_choice"} and q.choices
             and len(q.correct_choices) == 1)
    wrong_choice = next(k for k in q.choices if k not in q.correct_choices)
    session = client.post("/v1/practice/sessions", headers=headers,
                          json={"cartridge": cartridge_id, "length": 1}).json()
    sid = session["session_id"]
    with db.tx() as conn:
        conn.execute("UPDATE sessions SET items=? WHERE id=?", (json.dumps([q.id]), sid))
    item = client.get(f"/v1/practice/sessions/{sid}/next", headers=headers).json()["item"]
    result = client.post(f"/v1/practice/sessions/{sid}/answer", headers=headers,
                         json={"item_id": item["id"], "response": wrong_choice}).json()
    assert not result["correct"] and result["attempt_id"] > 0
    return result["attempt_id"]


@pytest.mark.parametrize("cartridge_id", ["sat_rw", "act_english", "gre_verbal", "gmat_verbal"])
def test_english_wrong_attempt_builds_complete_tutor_handoff(monkeypatch, cartridge_id):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "e" * 32)
    db = Store(":memory:")
    model = ScriptedLLM({"message": "Let's compare your selected response with the verified explanation. Which part of the question should guide your choice?",
                         "final_answer": None})
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(model)))
    signup = client.post("/v1/auth/signup", json={"email": f"{cartridge_id}@example.test",
        "password": "longpass123", "birth_year": 1990}).json()
    headers = {"Authorization": "Bearer " + signup["token"]}
    _activate_paid(db, signup["student_id"])
    attempt_id = _wrong_attempt_for_cartridge(client, headers, db, cartridge_id)

    started = client.post("/v1/tutor/start", headers=headers, json={"attempt_id": attempt_id})
    assert started.status_code == 200, started.text
    thread_id = started.json()["thread_id"]
    stored = db.one("SELECT payload FROM tutor_threads WHERE id=? AND student=?",
                    (thread_id, signup["student_id"]))
    payload = json.loads(stored["payload"])
    assert payload["exam"] == client.app.state.cartridges[cartridge_id].exam.upper()
    assert payload["question"] and payload["student_answer"]
    assert payload["misconception"] and payload["misconception_name"]
    assert payload["corrected_step"] and payload["reference_solution"]
    assert payload["correct_answer"] == payload["answer_key"]
    assert len(model.calls) == 1
    prompt = model.calls[0]["prompt"]
    assert "verified_answer_key" in prompt and "verified_solution_steps" in prompt


def test_wrong_practice_attempt_starts_guarded_tutor_thread_and_logs_usage(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "z" * 32)
    db = Store(":memory:")
    model = ScriptedLLM({"message": "Let's inspect the relationship in the question. What should the first operation be?",
                         "final_answer": None})
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(model)))
    signup = client.post("/v1/auth/signup", json={"email": "adult@example.test",
        "password": "longpass123", "birth_year": 1990}).json()
    headers = {"Authorization": "Bearer " + signup["token"]}
    _activate_paid(db, signup["student_id"])
    attempt_id = _wrong_attempt(client, headers, db)

    started = client.post("/v1/tutor/start", headers=headers, json={"attempt_id": attempt_id})
    assert started.status_code == 200, started.text
    body = started.json()
    assert body["thread_id"].startswith("tt_")
    assert body["messages"][-1]["role"] == "assistant"
    assert "relationship" in body["messages"][-1]["content"]
    assert len(model.calls) == 1
    prompt = model.calls[0]["prompt"]
    assert "verified_answer_key" in prompt and "verified_solution_steps" in prompt
    # This direct exam tutor never touches the NCERT/Pinecone graph or solver agent.
    assert "pinecone" not in model.calls[0]["system"].casefold()

    follow = client.post(f"/v1/tutor/{body['thread_id']}/message", headers=headers,
                         json={"message": "Can you explain that another way?"})
    assert follow.status_code == 200
    assert len(follow.json()["messages"]) == 3
    usage = db.all("SELECT student, feature, input_tokens, output_tokens FROM llm_usage")
    assert len(usage) == 2 and all(u["student"] == signup["student_id"] for u in usage)
    assert all(u["feature"] == "talk_it_through" for u in usage)


def test_tutor_rejects_tampered_or_correct_attempt_and_enforces_plan_and_age(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "z" * 32)
    db = Store(":memory:")
    bad = ScriptedLLM({"message": "The correct answer is C. The total is 999.", "final_answer": "C"})
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(bad)))
    signup = client.post("/v1/auth/signup", json={"email": "tutor@example.test",
        "password": "longpass123", "birth_year": 1990}).json()
    headers = {"Authorization": "Bearer " + signup["token"]}
    attempt_id = _wrong_attempt(client, headers, db)
    assert client.post("/v1/tutor/start", headers=headers, json={"attempt_id": attempt_id}).status_code == 402
    _activate_paid(db, signup["student_id"])
    started = client.post("/v1/tutor/start", headers=headers, json={"attempt_id": attempt_id})
    assert started.status_code == 200
    assert started.json()["guarded"] is True
    assert "verified answer" in started.json()["messages"][-1]["content"]
    assert "999" not in started.json()["messages"][-1]["content"]

    minor = client.post("/v1/auth/signup", json={"email": "minor@example.test",
        "password": "longpass123", "birth_year": datetime.now().year - 15,
        "guardian_email": "guardian@example.test"}).json()
    _activate_paid(db, minor["student_id"])
    mh = {"Authorization": "Bearer " + minor["token"]}
    # Even a paid minor is blocked until P5's verified guardian flow sets consent.
    assert client.get("/v1/me", headers=mh).json()["features"]["talk_it_through"] is False
    assert client.post("/v1/tutor/start", headers=mh, json={"attempt_id": attempt_id}).status_code == 403


def test_tutor_attempt_and_thread_are_scoped_to_authenticated_student(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "z" * 32)
    db = Store(":memory:")
    model = ScriptedLLM({"message": "Let's examine the question's structure. What is the first relationship?",
                         "final_answer": None})
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(model)))
    a = client.post("/v1/auth/signup", json={"email": "one@example.test", "password": "longpass123", "birth_year": 1990}).json()
    b = client.post("/v1/auth/signup", json={"email": "two@example.test", "password": "longpass123", "birth_year": 1990}).json()
    ah, bh = ({"Authorization": "Bearer " + a["token"]}, {"Authorization": "Bearer " + b["token"]})
    _activate_paid(db, a["student_id"])
    _activate_paid(db, b["student_id"])
    attempt_id = _wrong_attempt(client, ah, db)
    assert client.post("/v1/tutor/start", headers=bh, json={"attempt_id": attempt_id}).status_code == 404
    started = client.post("/v1/tutor/start", headers=ah, json={"attempt_id": attempt_id}).json()
    assert client.get(f"/v1/tutor/{started['thread_id']}", headers=bh).status_code == 404


def test_english_tutor_guard_falls_back_on_wrong_key_and_invented_number(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "e" * 32)
    db = Store(":memory:")
    bad = ScriptedLLM({"message": "The correct answer is A. There are 999 catalogued maps.",
                       "final_answer": "A"})
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(bad)))
    signup = client.post("/v1/auth/signup", json={"email": "sat-guard@example.test",
        "password": "longpass123", "birth_year": 1990}).json()
    headers = {"Authorization": "Bearer " + signup["token"]}
    _activate_paid(db, signup["student_id"])
    attempt_id = _wrong_attempt_for_cartridge(client, headers, db, "sat_rw")
    started = client.post("/v1/tutor/start", headers=headers, json={"attempt_id": attempt_id})
    assert started.status_code == 200, started.text
    body = started.json()
    assert body["guarded"] is True
    assistant_text = body["messages"][-1]["content"]
    assert "verified answer" in assistant_text.casefold()
    assert "999" not in assistant_text
    assert "answer is A" not in assistant_text


def test_talk_it_through_entry_points_exist_on_practice_mock_and_notebook():
    app_html = (Path(__file__).resolve().parents[1] / "web" / "app.html").read_text(encoding="utf-8")
    assert 'id="talk" data-attempt="${g.attempt_id}"' in app_html
    assert 'data-tutor="${q.attempt_id}"' in app_html
    assert 'data-tutor="${m.attempt_id}"' in app_html     # notebook now renders learning-engine records
    assert 'post("/v1/tutor/start",{attempt_id:attemptId})' in app_html


def test_tutor_student_data_routes_reject_missing_and_forged_bearer_tokens(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 32)
    db = Store(":memory:")
    model = ScriptedLLM({"message": "Let's inspect the verified working step. What do you notice?",
                         "final_answer": None})
    client = TestClient(create_app(serve_web=False, db=db, tutor_service=ExamTutor(model)))
    signup = client.post("/v1/auth/signup", json={"email": "secure-tutor@example.test",
        "password": "longpass123", "birth_year": 1990}).json()
    headers = {"Authorization": "Bearer " + signup["token"]}
    _activate_paid(db, signup["student_id"])
    attempt_id = _wrong_attempt(client, headers, db)

    for authorization in (None, "Bearer forged-token"):
        route_headers = {} if authorization is None else {"Authorization": authorization}
        assert client.post("/v1/tutor/start", headers=route_headers,
                           json={"attempt_id": attempt_id}).status_code in {401, 403}

    started = client.post("/v1/tutor/start", headers=headers,
                          json={"attempt_id": attempt_id}).json()
    thread_id = started["thread_id"]
    for authorization in (None, "Bearer forged-token"):
        route_headers = {} if authorization is None else {"Authorization": authorization}
        assert client.get(f"/v1/tutor/{thread_id}", headers=route_headers).status_code in {401, 403}
