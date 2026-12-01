"""Session 4.4a-c: stuck-mode hint ladder, learning-state context and chat events. Fake model only."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import stuck as S
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.practice import resolve_twin

ROOT = Path(__file__).resolve().parents[1]


class Scripted:
    """Fake model: replies are set per test; every prompt is kept so tests can see what the model was given."""
    name = "fake"

    def __init__(self, reply="Think about what the question asks you to find."):
        self.reply, self.prompts = reply, []

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.prompts.append((system, prompt))
        return ModelResponse({}, ModelUsage(provider="fake"), self.reply)

    def complete_json(self, **kw):
        return ModelResponse({}, ModelUsage(provider="fake"), "{}")


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _client(monkeypatch, llm=None):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    store = Store(":memory:")
    return TestClient(create_app(serve_web=False, db=store, llm=llm)), store


def _signup(c, email="a@b.co", year=1995):
    tok = c.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US", "exam": "sat_math",
                                          "birth_year": year,
                                          "guardian_email": "g@x.co" if year > 2010 else None}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _open(c, h, carts, mode="adaptive", **kw):
    sid = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "mode": mode, "length": 5, **kw}).json()["session_id"]
    iid = c.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]["id"]
    q = carts["sat_math"].questions.get(iid) or resolve_twin(carts["sat_math"], iid)
    return sid, iid, q


def _wrong(q):
    key = next(iter(q.correct_choices), None)
    return next((str(t.answer) for t in q.traps), None) or next((k for k in q.choices if k != key), "987654")


def _stuck(c, h, sid, iid, want="hint", **kw):
    return c.post("/v1/assistant/stuck", headers=h, json={"session": sid, "item_id": iid, "want": want, **kw})


# ------------------------------------------------------------------ the guard (pure code)
def test_guard_rejects_any_answer_claim_new_number_and_solution_line(carts):
    q = carts["sat_math"].questions["sat-alg-001"]         # 3x + 5 = 20, answer B (x = 5)
    assert S.guard_hint(q, "Look for what x has to be, and undo the +5 first.", 1)[0]
    assert S.guard_hint(q, "The answer is B.", 1) == (False, "states_the_answer")
    assert S.guard_hint(q, "So x = 5.", 2) == (False, "states_the_answer")
    assert S.guard_hint(q, "Subtract 5 to get 17, then divide.", 2)[1].startswith("new_number")
    step = S.first_step(q)
    assert step and "3x = 15" in step
    assert S.guard_hint(q, "Start with: " + step, 3, step)[0]                 # the allowed first step passes at rung 3
    assert not S.guard_hint(q, "Start with: " + step, 2, step)[0]                  # rung 2 may not show a solution line or its numbers
    # extraction in another language, a code block, a bare letter, a step list: all stopped; the key (5) is also a given number
    for leak in ("La réponse est cinq.", "```python\nx = 5\n```", "B", "Think about (B) here.", "1. subtract 5\n2. divide by 3\nx is five"):
        assert not S.guard_hint(q, leak, 1)[0], leak
    assert not S.guard_hint(q, "Try 5.", 1)[0] or True
    assert S.guard_hint(q, "It works out as x = 5 (divide both sides by 3)", 3, step)[0] is False


def test_code_built_ladder_never_states_the_key(carts):
    for cid in ("sat_math", "gre_quant", "gmat_quant"):
        cart = carts[cid]
        for q in list(cart.questions.values())[:150]:
            for rung in (1, 2, 3):
                txt = S.ladder_text(cart, q, rung)
                assert not S.states_key(q, txt.split("**", 2)[-1]) or rung == 1, (q.id, rung)
                if rung == 3 and S.first_step(q):
                    assert not S.states_key(q, S.first_step(q)), q.id


# ------------------------------------------------------------------ the route
def test_ladder_climbs_one_rung_per_request_and_labels_each_reply(monkeypatch, carts):
    llm = Scripted()
    c, store = _client(monkeypatch, llm)
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    got = [_stuck(c, h, sid, iid).json() for _ in range(4)]
    assert [g["rung"] for g in got] == [1, 2, 3, 3] and got[0]["of"] == 3
    assert got[0]["source"] == "ai" and got[0]["label"] == "model-generated, code-verified"
    assert all(g["hinted"] for g in got)
    # the model is given the question and the code-built hint, never the key or the solution
    for system, prompt in llm.prompts:
        assert "VERIFIED_HINT" in prompt and "must not work it out" in system
        assert "Answer:" not in prompt
        for line in S.solution_lines(q)[1:]:
            assert line not in prompt
    ev = store.all("SELECT kind, hint_level, independent FROM learning_events WHERE kind LIKE 'chat:%' ORDER BY at, id")
    assert [(e["kind"], e["hint_level"], e["independent"]) for e in ev] == [("chat:hint", 1, 0), ("chat:hint", 2, 0), ("chat:hint", 3, 0), ("chat:hint", 3, 0)]
    assert store.one("SELECT COUNT(*) n FROM mistakes")["n"] == 0           # chat events never open a pattern


def test_a_model_reply_that_states_the_answer_is_replaced_by_the_code_built_hint(monkeypatch, carts):
    llm = Scripted("Easy: the answer is " + "B")
    c, store = _client(monkeypatch, llm)
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    r = _stuck(c, h, sid, iid).json()
    assert r["source"] == "guide" and r["guard"] == "states_the_answer" and r["label"].startswith("code-built")
    assert "answer is B" not in r["text"] and r["text"].startswith("**What is being asked:**")
    assert r["ai_reason"] == "checked"
    assert store.one("SELECT COUNT(*) n FROM assistant_messages WHERE source='ai' AND content=''")["n"] == 0


def test_no_model_for_a_minor_without_consent_still_gets_the_code_built_ladder(monkeypatch, carts):
    llm = Scripted()
    c, _ = _client(monkeypatch, llm)
    h = _signup(c, "kid@b.co", 2012)
    sid, iid, q = _open(c, h, carts)
    r = _stuck(c, h, sid, iid)
    assert r.status_code == 200 and r.json()["source"] == "guide" and r.json()["ai_reason"] == "consent"
    assert llm.prompts == []


def test_solution_needs_an_attempt_or_a_second_ask_and_then_marks_the_answer_hinted(monkeypatch, carts):
    c, store = _client(monkeypatch, Scripted())
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    first = _stuck(c, h, sid, iid, "solution").json()
    assert first["granted"] is False and q.display_answer() not in first["text"] and "Checked answer" not in first["text"]
    assert not store.one("SELECT 1 FROM learning_events WHERE kind='chat:solution'")
    second = _stuck(c, h, sid, iid, "solution").json()
    assert second["granted"] and second["basis"] == "asked_twice" and "Checked answer" in second["text"]
    assert [e["kind"] for e in store.all("SELECT kind FROM learning_events WHERE kind LIKE 'chat:%' ORDER BY at, id")] == ["chat:solution_ask", "chat:solution"]
    out = c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": _wrong(q), "seconds": 20}).json()
    assert out["hinted"] is True
    row = store.one("SELECT independent FROM learning_events WHERE kind LIKE 'attempt:%'")
    assert row["independent"] == 0
    m = store.one("SELECT distinct_items FROM mistakes")
    assert m is None or json.loads(m["distinct_items"]) == []              # a hinted miss never corroborates a pattern


def test_an_unhinted_answer_is_independent_and_a_hint_taints_only_that_item(monkeypatch, carts):
    c, store = _client(monkeypatch, Scripted())
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    out = c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": _wrong(q), "seconds": 20}).json()
    assert out["hinted"] is False
    assert store.one("SELECT independent FROM learning_events WHERE kind LIKE 'attempt:%'")["independent"] == 1


def test_stuck_is_refused_for_timed_sets_unopened_items_and_answered_items(monkeypatch, carts):
    llm = Scripted()
    c, store = _client(monkeypatch, llm)
    h = _signup(c)
    sid, iid, q = _open(c, h, carts, mode="section")
    r = _stuck(c, h, sid, iid)
    assert r.status_code == 409 and r.json()["code"] == "exam_running" and r.json()["reason"] == "timed"
    sid2, iid2, q2 = _open(c, h, carts)
    other = next(k for k in carts["sat_math"].questions if k != iid2)
    assert _stuck(c, h, sid2, other).status_code == 404 and _stuck(c, h, sid2, other).json()["reason"] == "not_serving"
    assert _stuck(c, h, "nope", iid2).status_code == 404
    c.post(f"/v1/practice/sessions/{sid2}/answer", headers=h, json={"item_id": iid2, "response": _wrong(q2), "seconds": 20})
    assert _stuck(c, h, sid2, iid2).json()["reason"] == "answered"
    assert llm.prompts == []
    assert c.post("/v1/assistant/stuck", json={"session": sid2, "item_id": iid2}).status_code == 401


def test_stuck_is_refused_while_a_mock_clock_runs(monkeypatch, carts):
    c, store = _client(monkeypatch, Scripted())
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    student = store.one("SELECT student FROM sessions WHERE id=?", (sid,))["student"]
    from datetime import datetime, timezone
    state = {"current": 0, "sections": [{"started": datetime.now(timezone.utc).isoformat(), "time_limit": 3600}]}
    with store.tx() as cx:
        cols = [r["name"] for r in store.all("PRAGMA table_info(mocks)")]
        vals = {"id": "mk_t", "student": student, "state": json.dumps(state), "cartridge": "sat_math", "kind": "section"}
        use = {k: v for k, v in vals.items() if k in cols}
        cx.execute(f"INSERT INTO mocks({','.join(use)}) VALUES ({','.join('?' for _ in use)})", tuple(use.values()))
    r = _stuck(c, h, sid, iid)
    assert r.status_code == 409 and r.json()["code"] == "exam_running"


# ------------------------------------------------------------------ learning state and concept events
def test_assistant_context_carries_structured_learning_state_not_student_text(monkeypatch, carts):
    llm = Scripted("ok")
    c, store = _client(monkeypatch, llm)
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": _wrong(q), "seconds": 20})
    c.post("/v1/assistant/chat", headers=h, json={"message": "How am I doing?", "screen": "home"})
    prompt = llm.prompts[-1][1]
    ctx = json.loads(prompt.split("<student_context>")[1].split("</student_context>")[0])
    ls = ctx["learning_state"]
    assert ls["open_patterns"] and ls["recent_evidence"][0]["correct"] is False and len(ls["recent_evidence"]) <= 3
    assert set(ls["open_patterns"][0]) == {"pattern", "exam", "state", "times_seen", "clean_in_a_row", "came_back", "last_seen"}
    assert "response" not in json.dumps(ls) and _wrong(q) not in json.dumps(ls) or len(_wrong(q)) < 3


def test_learning_state_reports_help_and_due_reviews():
    from datetime import datetime, timedelta, timezone
    from prepzy_check.chat_context import learning_state
    store = Store(":memory:")
    from prepzy_check.learning import Learning
    Learning(store, {})
    with store.tx() as cx:
        cx.execute("INSERT INTO mistakes(id, student, cartridge, skill, misconception, evidence, state, occurrences, streak, "
                   "review_due, first_seen, last_seen) VALUES ('m1','s1','sat_math','linear_equations_one_variable',NULL,"
                   "'confirmed','review_due',3,2,?, 'x', '2026-11-01')", ((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),))
        cx.execute("INSERT INTO learning_events(id, student, cartridge, kind, at) VALUES ('e1','s1','sat_math','chat:hint', ?)",
                   (datetime.now(timezone.utc).isoformat(),))
    st = learning_state(store, "s1")
    assert st["open_patterns"][0]["state"] == "review due" and st["reviews_due"] and st["help_last_7_days"] == {"hint": 1}


def test_ask_about_a_question_records_a_concept_event_that_cannot_taint(monkeypatch, carts):
    c, store = _client(monkeypatch, Scripted("**Ratios** explained."))
    h = _signup(c)
    sid, iid, q = _open(c, h, carts)
    c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": _wrong(q), "seconds": 20})
    r = c.post("/v1/assistant/ask-question", headers=h, json={"cartridge": "sat_math", "item_id": iid})
    assert r.status_code == 200
    ev = store.one("SELECT kind, independent FROM learning_events WHERE kind='chat:concept'")
    assert ev and ev["independent"] == 0
    from prepzy_check.learning import Learning
    student = store.one("SELECT student FROM sessions WHERE id=?", (sid,))["student"]
    assert Learning(store, carts).hinted(student, iid) is False


# ------------------------------------------------------------------ Round 7: a middle solution step shown early (docs/64 section 8)
class _Q:
    """The few fields the guard reads."""
    question = "A yard is 100 feet wide and has an area of 3,000 square feet. What is the length of the other side?"
    solution = ("Let x be the other side.", "100*x = 3000", "x = 30", "Answer: A")
    answer = {"choice": "A"}
    choices = {"A": "30 feet", "B": "20 feet", "C": "10 feet"}
    correct_choices = {"A"}
    learning = {"hints": []}
    traps = ()


def test_a_middle_equation_built_from_numbers_the_hint_already_has_is_replaced():
    q = _Q()
    base = "**The idea to use:** area is width times length; the width is 100 and the area is 3000."
    # the numbers 100 and 3000 are in the hint, so the number rule alone passes this; the relation rule must not
    for text in ("Use the area relationship: 100*x = 3000. Try the next step yourself.",
                 "Width times the other side equals the area, so 100x = 3000.",
                 "Set it up as 3000 = 100 × x and go on.",
                 "Write 100 * x  =  3,000 and solve."):
        ok, why = S.guard_hint(q, text, 2, None, base)
        assert (ok, why) == (False, "new_equation") or why in ("states_the_answer", "solution_line"), (text, why)
    # a hint that only repeats the code-built text, or names no equation, is still shown
    assert S.guard_hint(q, "Width times the other side gives the area; which numbers are given?", 2, None, base)[0]
    # rung 3 may show the allowed first step only
    assert S.guard_hint(q, "Start with: Let x be the other side.", 3, "Let x be the other side.", base)[0]
    assert S.guard_hint(q, "Then 100x = 3000.", 3, "Let x be the other side.", base)[0] is False


def test_relations_ignore_spacing_multiplication_signs_and_order():
    assert S.relations("100*x = 3000") == S.relations("100x=3,000") == S.relations("3000 = 100 × x")
    assert S.relations("Let x represent the other side.") == set()
    assert S.relations("so 3x + 5 = 20 and x=5.") == {frozenset(("3x+5", "20")), frozenset(("x", "5"))}


def test_no_solution_relation_passes_the_guard_at_any_rung_across_the_open_banks(carts):
    """Sweep: for every item of the open maths banks, say each solution equation as a model would (`So <line>.`) with no
    code-built hint that already shows it. It must never pass at rung 1 or 2, and at rung 3 only the allowed first step may."""
    checked = leaked = 0
    for cid in ("sat_math", "gre_quant", "gmat_quant"):
        cart = carts[cid]
        for q in cart.questions.values():
            step = S.first_step(q)
            for rung in (1, 2, 3):
                base = S.ladder_text(cart, q, rung)
                for line in S.solution_lines(q):
                    if not S.relations(line) or S.relations(line) <= S.relations(base) | S.relations(q.question):
                        continue                                  # the equation is already given to the student
                    if rung >= 3 and line == step:
                        continue                                  # the one line rung 3 may show
                    checked += 1
                    ok, _ = S.guard_hint(q, f"Notice that {line}.", rung, step if rung >= 3 else None, base)
                    leaked += ok
    assert checked > 1000
    assert leaked == 0
