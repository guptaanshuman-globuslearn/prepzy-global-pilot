"""Task 6 (docs/59 4e): the learning evidence of a check on a question that is not in the bank."""
import json

from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse
from prepzy_check import erasure, retention
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.flags import Flags
from prepzy_check.learning import Learning
from prepzy_check import misconceptions as mc
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore

Q = "A club sells 3 tickets for 7 dollars each and adds a 4 dollar fee to the order. What is the total cost?"


def _misconception():
    cart = load_all("cartridges", include_unserved=True)["sat_math"]
    return next(m for sk in cart.skills for m in mc.for_skill(sk))


class Fake:
    name = "fake"

    def __init__(self, model, diag=None):
        self.model, self.diag = model, diag

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        data = json.loads(prompt)
        if "misconceptions" in data:
            return ModelResponse(self.diag or {"misconception": None})
        if "lines" in data:
            return ModelResponse({"lines": [{"relations": [ln]} if "=" in ln and not ln.lower().startswith("answer")
                                            else {"answer": ln[8:]} for ln in data["lines"]]})
        return ModelResponse({"variables": {}, "equations": [], "target": "3*7 + 4"})


def _client(tmp_path, diag=None):
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path / "p", b"profile-secret-for-offbank-evidence")
    app = create_app(llm=ScriptedLLM({"steps": [], "concept_tags": []}), reader=TranscriptReader(), db=db,
                     serve_web=False, store=profiles)
    client = TestClient(app)
    r = client.post("/v1/auth/signup", json={"email": "ob-adult@example.test", "password": "CorrectHorse9!",
                                              "birth_year": 1990})
    assert r.status_code == 200, r.text
    flags = Flags(db)
    for pct in (5, 25, 100):
        flags.update({"checker_v2": {"on": True, "percent": pct}}, "owner")
    app.state.checker.v2_models = (Fake("model-a", diag), Fake("model-b"), None)
    return client, db, profiles, r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}


def _check(client, headers, working, key=None):
    body = {"cartridge": "sat_math", "question_text": Q, "working": working}
    if key:
        body["attempt_key"] = key
    r = client.post("/v1/check", headers=headers, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_off_bank_check_records_evidence_and_a_suspected_pattern(tmp_path):
    m = _misconception()
    client, db, profiles, sid, h = _client(tmp_path, {"misconception": m.id, "wrong_equation": "x = 3 + 7 + 4"})
    before = profiles.load(sid, profiles.issue_token(sid)).skills
    out = _check(client, h, "3 + 7 + 4 = 14\nAnswer: 14", "ob-key-0001")
    assert out["verdict"] == "incorrect" and out["v2"]["possible_misconception"]["id"] == m.id
    rows = db.all("SELECT * FROM offbank_evidence WHERE student=?", (sid,))
    assert len(rows) == 1
    e = rows[0]
    assert e["input_mode"] == "typed" and e["verdict"] == "incorrect" and e["independent"] == 1
    assert e["checker_version"].startswith("checker-v2") and e["rule_version"] and e["prompt_version"]
    assert e["question_text"] == Q and e["question_hash"] and e["working_hash"]
    assert json.loads(e["diagnosis"])["evidence"] == "suspected"
    assert e["skill"] == m.skill and e["skill_source"] == "misconception_library" and e["mapping"] == "weak"
    mk = db.one("SELECT * FROM mistakes WHERE id=?", (e["mistake_id"],))
    assert mk["evidence"] == "suspected" and mk["state"] == "detected" and mk["origin_item"] is None
    assert mk["misconception"] == m.id and mk["distinct_items"] == "[]"
    ev = db.one("SELECT * FROM learning_events WHERE id=?", (e["event_id"],))
    assert ev["kind"] == "attempt:check" and ev["independent"] == 1 and ev["correct"] == 0
    assert profiles.load(sid, profiles.issue_token(sid)).skills == before          # mastery untouched


def test_a_retry_or_a_repeat_is_one_attempt(tmp_path):
    m = _misconception()
    client, db, _, sid, h = _client(tmp_path, {"misconception": m.id, "wrong_equation": "x = 3 + 7 + 4"})
    _check(client, h, "3 + 7 + 4 = 14\nAnswer: 14", "ob-key-0002")
    _check(client, h, "3 + 7 + 4 = 14\nAnswer: 14", "ob-key-0002")            # a retry with the same key
    _check(client, h, "3 + 7 + 4 = 14\nAnswer: 14", "ob-key-0003")            # a deliberate re-submission, same work
    assert db.one("SELECT COUNT(*) n FROM offbank_evidence WHERE student=?", (sid,))["n"] == 1
    assert db.one("SELECT COUNT(*) n FROM learning_events WHERE student=? AND kind='attempt:check'", (sid,))["n"] == 1


def test_no_misconception_record_unless_code_reproduced_the_wrong_answer(tmp_path):
    m = _misconception()
    client, db, _, sid, h = _client(tmp_path, {"misconception": m.id, "wrong_equation": "x = 3 + 7 + 5"})
    out = _check(client, h, "3 + 7 + 4 = 14\nAnswer: 14", "ob-key-0004")
    assert out["verdict"] == "incorrect" and out["v2"]["possible_misconception"] is None
    e = db.one("SELECT * FROM offbank_evidence WHERE student=?", (sid,))
    assert e["diagnosis"] is None and e["skill"] is None and e["mistake_id"] is None
    assert db.one("SELECT COUNT(*) n FROM mistakes WHERE student=?", (sid,))["n"] == 0


def test_correct_off_bank_work_is_recorded_without_a_mistake_or_mastery(tmp_path):
    client, db, profiles, sid, h = _client(tmp_path)
    out = _check(client, h, "3*7 + 4 = 25\nAnswer: 25", "ob-key-0005")
    assert out["verdict"] == "correct"
    e = db.one("SELECT * FROM offbank_evidence WHERE student=?", (sid,))
    assert e["verdict"] == "correct" and e["skill"] is None and e["mistake_id"] is None and e["event_id"] is None
    assert profiles.load(sid, profiles.issue_token(sid)).skills == {}


def test_a_check_that_was_held_is_not_evidence(tmp_path):
    client, db, _, sid, h = _client(tmp_path)
    client.app.state.checker.v2_models = (Fake("model-a"), Fake("model-a"), None)         # same model: v2 off
    r = client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_text": Q,
                                                  "working": "3*7 + 4 = 25\nAnswer: 25", "attempt_key": "ob-key-0006"})
    assert r.status_code == 200 and r.json()["verdict"] not in ("correct", "incorrect")
    assert db.one("SELECT COUNT(*) n FROM offbank_evidence WHERE student=?", (sid,))["n"] == 0


def _learning(tmp_path):
    db = Store(":memory:")
    return Learning(db, load_all("cartridges", include_unserved=True)), db


def test_guided_or_hinted_work_is_never_independent_evidence(tmp_path):
    m = _misconception()
    lrn, db = _learning(tmp_path)
    diag = {"id": m.id, "evidence": "suspected", "rule": "x = 3 + 7 + 4", "reproduced_answer": "14"}
    out = lrn.observe_offbank("s1", "sat_math", question=Q, lines=["3 + 7 + 4 = 14", "Answer: 14"],
                              input_mode="guided", verdict="incorrect", checker_version="checker-v2-x",
                              diagnosis=diag, assisted=True, assisted_by="guided")
    e = db.one("SELECT * FROM offbank_evidence WHERE id=?", (out["evidence_id"],))
    assert e["independent"] == 0 and e["assisted_by"] == "guided"
    assert db.one("SELECT independent FROM learning_events WHERE id=?", (e["event_id"],))["independent"] == 0


def test_the_same_working_typed_then_photographed_counts_once_and_weak_evidence_never_reopens(tmp_path):
    m = _misconception()
    lrn, db = _learning(tmp_path)
    diag = {"id": m.id, "evidence": "suspected", "rule": "x = 3 + 7 + 4", "reproduced_answer": "14"}
    kw = dict(question=Q, verdict="incorrect", checker_version="checker-v2-x", diagnosis=diag)
    a = lrn.observe_offbank("s1", "sat_math", lines=["3 + 7 + 4 = 14", "Answer: 14"], input_mode="typed", **kw)
    b = lrn.observe_offbank("s1", "sat_math", lines=["3+7+4=14", "Answer:14"], input_mode="photo_confirmed", **kw)
    assert b["duplicate"] is True and b["evidence_id"] == a["evidence_id"]
    mid = a["mistake"]["id"]
    with db.tx() as c:                                         # the pattern was fixed earlier
        c.execute("UPDATE mistakes SET state='mastered', mastered_at='2026-01-01T00:00:00+00:00' WHERE id=?", (mid,))
    lrn.observe_offbank("s1", "sat_math", lines=["3 + 7 + 4 = 14", "Answer: 14", "so 14"], input_mode="typed", **kw)
    row = db.one("SELECT * FROM mistakes WHERE id=?", (mid,))
    assert row["state"] == "mastered" and row["evidence"] == "suspected" and row["occurrences"] == 2   # not reopened


def test_text_is_blanked_after_the_retention_window_and_the_record_is_erased_with_the_student(tmp_path):
    m = _misconception()
    lrn, db = _learning(tmp_path)
    diag = {"id": m.id, "evidence": "suspected", "rule": "x = 3 + 7 + 4", "reproduced_answer": "14"}
    out = lrn.observe_offbank("s1", "sat_math", question=Q, lines=["3 + 7 + 4 = 14", "Answer: 14"], input_mode="typed",
                              verdict="incorrect", checker_version="checker-v2-x", diagnosis=diag,
                              proven_error={"line": 1, "basis": "proof", "violated_relation": "x"},
                              error_line_text="3 + 7 + 4 = 14")
    with db.tx() as c:
        c.execute("UPDATE offbank_evidence SET created=datetime('now','-31 days') WHERE id=?", (out["evidence_id"],))
    res = retention.purge_expired(db)
    assert res["offbank_evidence_text"] == 1
    e = db.one("SELECT * FROM offbank_evidence")
    assert e["question_text"] is None and e["error_line_text"] is None and e["question_hash"]      # the record stays
    exp = erasure.export_student(db, None, "s1")
    assert exp["tables"]["offbank_evidence"][0]["proven_error"]["basis"] == "proof"
    erasure.erase_student(db, None, "s1", b"k" * 32)
    assert db.one("SELECT COUNT(*) n FROM offbank_evidence")["n"] == 0


def _misconception_with_a_second_family():
    """A sat_math misconception that a question family sets (so a fresh question of a different family exists)."""
    from prepzy_check.learning import confirmation_available
    cart = load_all("cartridges", include_unserved=True)["sat_math"]
    return next(m for sk in cart.skills for m in mc.for_skill(sk) if confirmation_available("sat_math", m.skill, m.id))


def test_acceptance_unfamiliar_solution_to_proven_error_to_fresh_question_to_independent_success(tmp_path):
    """The owner's acceptance test, with fake models for the two formalisations and the diagnosis:
    1. a student submits a solution to a question that is not in the bank;
    2. Prepzy states what it can prove (the answer is wrong), without naming a cause it cannot prove;
    3. a misconception is offered only as 'suspected', because code reproduced the student's wrong answer with it;
    4. the pattern is on the student's list and Prepzy serves a fresh, different question that sets the same trap;
    5. an independent correct answer is recorded as independent evidence (the first of the ladder; review, transfer
       and retention follow the existing rules in learning.py, which are unchanged)."""
    m = _misconception_with_a_second_family()
    client, db, profiles, sid, h = _client(tmp_path, {"misconception": m.id, "wrong_equation": "x = 3 + 7 + 4"})
    out = _check(client, h, "3 + 7 + 4 = 14\nAnswer: 14", "ob-key-accept")
    assert out["verdict"] == "incorrect" and out["v2"]["answer_correct"] is False                      # (2)
    assert out["misconception"] is None and out["v2"]["possible_misconception"]["evidence"] == "suspected"   # (3)
    mk = db.one("SELECT * FROM mistakes WHERE student=?", (sid,))
    assert mk["evidence"] == "suspected" and mk["origin_item"] is None                                    # (4)
    nxt = client.post(f"/v1/learning/mistakes/{mk['id']}/next", headers=h).json()
    item = nxt["item"]
    assert item is not None and item["question"] != Q and item["id"] != "offbank"                          # a different question
    cart = client.app.state.learning.carts["sat_math"]
    from prepzy_check.learning import _key, _resolve
    q = _resolve(cart, item["id"])
    good = client.post(f"/v1/learning/mistakes/{mk['id']}/answer", headers=h,
                       json={"item_id": item["id"], "response": _key(q) if not isinstance(_key(q), list) else _key(q)[0]})
    assert good.status_code == 200 and good.json()["correct"] is True                                      # (5)
    ev = db.one("SELECT * FROM learning_events WHERE mistake_id=? AND kind LIKE 'attempt:remediation%' "
                "ORDER BY at DESC", (mk["id"],))
    assert ev["independent"] == 1 and ev["correct"] == 1
    assert db.one("SELECT streak FROM mistakes WHERE id=?", (mk["id"],))["streak"] == 1
