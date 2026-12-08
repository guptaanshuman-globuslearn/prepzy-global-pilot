"""Solve it step by step (guided.py): the Prepzy.ai doubt-solver flow on SAT/GRE/GMAT, where code checks every step,
help escalates only on request, the verified solution is the only solution, and nothing here is mastery evidence."""
from test_v22_modalities import QID, world  # noqa: F401  (fixture)


def _start(client, h):
    r = client.post("/v1/guided", headers=h, json={"cartridge": "sat_math", "question_id": QID})
    assert r.status_code == 200
    return r.json()


def test_each_step_is_judged_by_code_and_the_solution_stays_hidden_until_the_end(world):
    client, db, app, account = world
    sid_, h = account("guided@example.test")
    s = _start(client, h)
    assert s["status"] == "open" and s["steps_checkable"] and s["solution"] is None
    s = client.post(f"/v1/guided/{s['id']}/step", headers=h, json={"working": "0.8P = 40"}).json()
    assert s["turns"][-1]["kind"] == "progress" and s["status"] == "open"
    s = client.post(f"/v1/guided/{s['id']}/step", headers=h, json={"working": "0.8P = 40\nP = 40*0.8"}).json()
    assert s["turns"][-1]["kind"] == "wrong" and "Line 2" in s["turns"][-1]["text"] and s["solution"] is None
    s = client.post(f"/v1/guided/{s['id']}/step", headers=h, json={"working": "0.8P = 40\nP = 50"}).json()
    assert s["status"] == "solved" and s["turns"][-1]["kind"] == "solved" and s["solution"]
    # never mastery evidence: no attempt event, one non-independent 'guided' event, and the item is now seen
    assert db.one("SELECT COUNT(*) n FROM learning_events WHERE student=? AND kind LIKE 'attempt:%'", (sid_,))["n"] == 0
    ev = db.one("SELECT independent, detail FROM learning_events WHERE student=? AND kind='guided'", (sid_,))
    assert ev["independent"] == 0 and '"solved"' in ev["detail"]
    assert QID in app.state.learning._seen(sid_)


def test_help_escalates_key_idea_method_steps_then_the_full_solution(world):
    client, db, app, account = world
    _, h = account("stuck@example.test")
    s = _start(client, h)
    kinds = []
    for _ in range(6):
        s = client.post(f"/v1/guided/{s['id']}/hint", headers=h).json()
        kinds.append(s["turns"][-1]["kind"])
        if s["status"] != "open":
            break
    assert kinds[:2] == ["hint1", "hint2"] and kinds[-1] == "solution"
    assert s["status"] == "revealed" and s["help_level"] == 5 and s["solution"]
    prepzy = [t["text"] for t in s["turns"] if t["who"] == "prepzy"]
    assert prepzy[1].startswith("Key idea") and prepzy[2].startswith("Method")
    assert any(t["text"].startswith("Next step") for t in s["turns"])


def test_a_session_resumes_and_belongs_only_to_its_student(world):
    client, db, app, account = world
    _, h = account("owner@example.test")
    _, other = account("other@example.test")
    s = _start(client, h)
    assert _start(client, h)["id"] == s["id"]                                    # resumes the open session
    assert client.get(f"/v1/guided/{s['id']}", headers=other).status_code == 404
    assert client.post(f"/v1/guided/{s['id']}/hint", headers=other).status_code == 404
    assert client.post("/v1/guided", headers=h, json={"cartridge": "sat_math", "question_id": "nope"}).status_code == 404


def test_coming_soon_exams_are_refused(world, monkeypatch):
    client, db, app, account = world
    monkeypatch.setenv("PREPZY_COMING_SOON", "gmat_quant")     # nothing is coming soon by default: mark one
    _, h = account("soon@example.test")
    r = client.post("/v1/guided", headers=h, json={"cartridge": "gmat_quant", "question_id": "x"})
    assert r.status_code == 403 and r.json()["code"] == "coming_soon"
