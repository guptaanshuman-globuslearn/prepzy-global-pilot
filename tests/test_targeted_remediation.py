from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.twins import resolve, twin_for


def _right(q):
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def test_mistake_notebook_launches_exact_twin_and_tracks_spaced_mastery(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "r" * 32)
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=True, db=db))
    signup = client.post("/v1/auth/signup", json={
        "email": "targeted-remediation@example.test", "password": "correct-pass-1",
        "birth_year": 1990, "exam": "sat_math",
    })
    assert signup.status_code == 200
    headers = {"Authorization": "Bearer " + signup.json()["token"]}
    cart = client.app.state.cartridges["sat_math"]
    original = next(q for q in cart.questions.values()
                    if any(t.misconception for t in q.traps) and q.choices)
    trap = next(t for t in original.traps if t.misconception)

    # Record an ordinary bank-question mistake through the same practice API students use.
    session = client.post("/v1/practice/sessions", headers=headers,
                          json={"cartridge": "sat_math", "length": 1})
    assert session.status_code == 200
    sid = session.json()["session_id"]
    with db.tx() as conn:
        import json
        conn.execute("UPDATE sessions SET items=? WHERE id=?", (json.dumps([original.id]), sid))
    first = client.get(f"/v1/practice/sessions/{sid}/next", headers=headers).json()["item"]
    wrong = str(trap.answer)
    result = client.post(f"/v1/practice/sessions/{sid}/answer", headers=headers,
                         json={"item_id": first["id"], "response": wrong})
    assert result.status_code == 200 and result.json()["correct"] is False

    # v0.13: the legacy /v1/notebook was removed. The learning engine lists the mistake and
    # /v1/twin issues the same deterministic twin the notebook used to attach to it.
    listed = client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=headers)
    assert listed.status_code == 200
    assert any(m["misconception"] == trap.misconception for m in listed.json()["mistakes"])
    twin_resp = client.get("/v1/twin", params={"cartridge_id": "sat_math", "question_id": original.id,
                                               "misconception": trap.misconception, "attempt": 1})
    assert twin_resp.status_code == 200
    pattern = {"twin_id": twin_resp.json()["id"]}
    assert pattern["twin_id"]

    # Target exactly the notebook's generated twin; no generic mistake set.
    targeted = client.post("/v1/practice/sessions", headers=headers, json={
        "cartridge": "sat_math", "mode": "targeted", "length": 1,
        "item_id": pattern["twin_id"], "misconception": trap.misconception,
    })
    assert targeted.status_code == 200
    item = client.get(f"/v1/practice/sessions/{targeted.json()['session_id']}/next",
                      headers=headers).json()["item"]
    assert item["id"] == pattern["twin_id"]
    correct_q = resolve(cart, item["id"])
    answer = client.post(f"/v1/practice/sessions/{targeted.json()['session_id']}/answer",
                         headers=headers, json={"item_id": item["id"], "response": str(_right(correct_q))})
    assert answer.status_code == 200 and answer.json()["correct"] is True
    # v0.22.1 (E5): one misconception authority. Targeted practice no longer runs the legacy
    # mistake_progress machine; its answers reach the learning engine as practice evidence only.
    sid_ = signup.json()["student_id"]
    assert db.one("SELECT COUNT(*) n FROM mistake_progress WHERE student=?", (sid_,))["n"] == 0
    ev = db.one("SELECT kind, correct, idem FROM learning_events WHERE student=? AND item_id=? AND kind LIKE "
                "'attempt:%'", (sid_, item["id"]))
    assert ev["kind"] == "attempt:practice" and ev["correct"] == 1 and ev["idem"].startswith("attempt:")
    rec = next(m for m in client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"},
                                     headers=headers).json()["mistakes"] if m["misconception"] == trap.misconception)
    assert rec["state"] in ("detected", "diagnosed") and rec["streak"] == 0   # only Fix my mistakes advances it


def test_twin_endpoint_can_generate_a_twin_from_a_twin():
    cart = __import__("prepzy_check.cartridge", fromlist=["load_all"]).load_all("cartridges", include_unserved=True)["sat_math"]
    original = next(q for q in cart.questions.values()
                    if any(t.misconception for t in q.traps) and q.choices)
    misconception = next(t.misconception for t in original.traps if t.misconception)
    first = twin_for(cart, original, misconception=misconception)
    client = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    second = client.get("/v1/twin", params={"cartridge_id": "sat_math", "question_id": first.id,
                                            "misconception": misconception, "attempt": 1})
    assert second.status_code == 200
    assert second.json()["id"].startswith("twin-")
    assert second.json()["id"] != first.id


def test_targeted_sessions_no_longer_write_the_legacy_progress_machine():
    from prepzy_check.practice import Practice
    from prepzy_check.cartridge import load_all
    db = Store(":memory:")
    cart = load_all("cartridges", include_unserved=True)["sat_math"]
    q = next(q for q in cart.questions.values() if any(t.misconception for t in q.traps))
    misconception = next(t.misconception for t in q.traps if t.misconception)
    practice = Practice(db, {"sat_math": cart})
    twin = twin_for(cart, q, misconception=misconception, attempt=11)
    session = practice.start("student", "sat_math", "targeted", 1, item_id=twin.id,
                             misconception=misconception)
    trap = next(t for t in twin.traps if t.misconception == misconception)
    practice.next("student", session["session_id"])
    practice.answer("student", session["session_id"], twin.id, str(trap.answer))
    assert db.one("SELECT COUNT(*) n FROM mistake_progress")["n"] == 0
