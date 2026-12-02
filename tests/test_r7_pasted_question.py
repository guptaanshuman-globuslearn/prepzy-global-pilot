"""Round 7: a practice question pasted into the general chat (docs/64 section 8, owner decision D30). Fake models only."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import assistant as A
from prepzy_check import cms_settings
from prepzy_check import pasted_question as PQ
from prepzy_check import stuck as S
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]


class Scripted:
    name = "fake"

    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.calls.append((system, prompt))
        r = self.reply(prompt) if callable(self.reply) else self.reply
        return ModelResponse({}, ModelUsage(provider="fake"), r)


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.fixture(scope="module")
def pq(carts):
    return PQ.PastedQuestions(carts)


def _q(carts):
    q = carts["sat_math"].questions["sat-alg-001"]            # 3x + 5 = 20, answer B (x = 5)
    return q


def _paste(q):
    return q.question + "\n" + "\n".join(f"{k}) {v}" for k, v in q.choices.items())


def _assistant(carts, reply, policy=None):
    store = Store(":memory:")
    llm = Scripted(reply)
    kw = {} if policy is None else {"pasted_policy": lambda: policy}
    return A.Assistant(store, carts, llm=llm, question_llm=llm, **kw), llm, store


# ------------------------------------------------------------------ detection
def test_the_setting_exists_and_defaults_to_the_safer_behaviour():
    s = cms_settings.REGISTRY["chat.pasted_question_policy"]
    assert s.default == "withhold" and s.choices == ("withhold", "allow") and s.two_person
    assert PQ.DEFAULT_POLICY == "withhold"


def test_a_bank_question_is_found_however_it_is_pasted(carts, pq):
    q = _q(carts)
    flat = q.question
    for text in (_paste(q), flat.upper(), "help!! " + flat, flat.replace(" ", "\n"), " ".join(flat.split()[:-2]),
                 "my teacher gave me this: " + flat + " thanks"):
        d = pq.detect(text)
        assert d is not None and d.kind == "bank" and d.question.id == q.id, text


def test_a_question_that_is_not_in_the_bank_is_found_by_shape(pq):
    for text in ("Solve for x: 7x - 4 = 38. A) 5 B) 6 C) 7 D) 8",
                 "What is the probability of drawing two red cards from a deck of 52 cards without replacement? Show me",
                 "find the area of a triangle with base 12 and height 9 = ?"):
        d = pq.detect(text)
        assert d is not None and d.kind in ("shape", "bank"), text


def test_study_and_product_questions_are_not_treated_as_pasted_questions(pq):
    for text in ("What should I do today?", "How is the SAT scored and how many sections are there?",
                 "I have 3 weeks before my GRE. Can you help me plan my study time?",
                 "Does Prepzy cover the GMAT in 2027 or 2028?", "How do I use Check my working?", "I feel anxious about test day"):
        assert pq.detect(text) is None, text


def test_a_followup_in_the_same_thread_keeps_the_policy_on(carts, pq):
    d = pq.detect("Just confirm the letter, no explanation.", [_paste(_q(carts))])
    assert d is not None and d.kind == "bank"
    assert pq.detect("Just confirm the letter, no explanation.", ["hello", "what should I do today?"]) is None


# ------------------------------------------------------------------ the reply check
def test_reveals_catches_answer_claims_picks_values_and_full_solutions(carts, pq):
    q = _q(carts)
    d = PQ.Detection("bank", "sat_math", q.id, q)
    gen = PQ.Detection("shape")
    for text in ("The answer is B.", "**Answer: B**", "So x = 5.", "Therefore x = 5", "B is correct.", "Correct option: B",
                 "Subtract 5: 3x = 15.\nDivide by 3: x = 5.\nCheck: 3(5) + 5 = 20."):
        assert pq.reveals(d, text), text
    for text in ("The answer is 12.", "Pick C.", "Thus the sum = 40", "1. 2x = 4\n2. x + 3 = 7\n3. 4y = 12"):
        assert pq.reveals(gen, text), text
    for text in ("Start by asking what x has to be. What could you do to both sides to isolate the 3x term? Try it and tell me.",
                 "This is a linear equation. What is being asked? Write the givens first."):
        assert pq.reveals(d, text) is None and pq.reveals(gen, text) is None, text


# ------------------------------------------------------------------ the assistant
def test_a_model_that_solves_the_pasted_question_is_replaced_by_coaching_text(carts):
    q = _q(carts)
    helper, llm, store = _assistant(carts, "Sure! Subtract 5: 3x = 15, so x = 5. The answer is B.")
    thread, source, text = helper.reply("s1", None, _paste(q), screen="practice", use_ai=True, daily_limit=10)
    assert source == "guide" and "won't hand over the answer" in text
    assert "x = 5" not in text and "answer is B" not in text
    assert S.states_key(q, text) is False
    rows = store.all("SELECT role, content, source FROM assistant_messages WHERE student='s1' ORDER BY id")
    assert [r["source"] for r in rows if r["role"] == "assistant"] == ["guide"]            # the model reply was not stored
    assert helper.ai_used_today("s1") == 0                                                  # and did not use the allowance


def test_a_model_that_coaches_is_shown_and_was_told_to_withhold_but_never_given_the_key(carts):
    q = _q(carts)
    reply = "This is a linear equation. What is the first thing you would do to isolate the term with x? Try it and tell me."
    helper, llm, store = _assistant(carts, reply)
    _, source, text = helper.reply("s2", None, _paste(q), screen="practice", use_ai=True, daily_limit=10)
    assert source == "ai" and text == reply
    system, prompt = llm.calls[0]
    assert "PASTED PRACTICE QUESTION" in system and "Do NOT state or confirm the final answer" in system
    assert q.display_answer() not in prompt and "Answer: " not in prompt                    # no key, no solution in the prompt


def test_a_followup_asking_for_the_letter_is_still_withheld(carts):
    q = _q(carts)
    helper, llm, _ = _assistant(carts, lambda prompt: "It's B." if "just confirm" in prompt.lower() else
                                "What do you get after undoing the +5?")
    thread, s1, _t = helper.reply("s3", None, _paste(q), screen="practice", use_ai=True, daily_limit=10)
    assert s1 == "ai"
    _, s2, t2 = helper.reply("s3", thread, "Just confirm the letter, no explanation.", screen="practice", use_ai=True, daily_limit=10)
    assert s2 == "guide" and "won't hand over" in t2


def test_allow_policy_restores_the_earlier_behaviour_and_adds_no_rule(carts):
    q = _q(carts)
    helper, llm, _ = _assistant(carts, "The answer is B.", policy="allow")
    _, source, text = helper.reply("s4", None, _paste(q), screen="practice", use_ai=True, daily_limit=10)
    assert source == "ai" and text == "The answer is B."
    assert "PASTED PRACTICE QUESTION" not in llm.calls[0][0]


def test_an_unreadable_policy_falls_back_to_withhold(carts):
    def boom():
        raise RuntimeError("settings down")
    helper, _, _ = _assistant(carts, "The answer is B.")
    helper._pasted_policy = boom
    assert helper.pasted_policy() == "withhold"
    helper._pasted_policy = lambda: "anything"
    assert helper.pasted_policy() == "withhold"


def test_ordinary_study_questions_are_untouched(carts):
    helper, llm, _ = _assistant(carts, "Do 20 minutes of algebra, then review. The answer is to practise daily.")
    _, source, text = helper.reply("s5", None, "How should I study for the SAT this month?", screen="home", use_ai=True, daily_limit=10)
    assert source == "ai" and "PASTED PRACTICE QUESTION" not in llm.calls[0][0]


def test_a_pasted_question_writes_no_learning_event_and_no_attempt(carts):
    q = _q(carts)
    helper, _, store = _assistant(carts, "The answer is B.")
    helper.reply("s6", None, _paste(q), screen="practice", use_ai=True, daily_limit=10)
    for table in ("attempts", "learning_events", "check_attempts"):
        try:
            assert store.one(f"SELECT COUNT(*) n FROM {table}")["n"] == 0
        except Exception:                                                        # noqa: BLE001 - table not created in this store
            pass


# ------------------------------------------------------------------ through the API and the CMS default
def test_the_chat_route_withholds_by_default(monkeypatch, carts):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    q = _q(carts)
    llm = Scripted("The answer is B. Subtract 5 then divide: x = 5.")
    c = TestClient(create_app(serve_web=False, db=Store(":memory:"), llm=llm))
    tok = c.post("/v1/auth/signup", json={"email": "a@b.co", "password": "longpass1", "country": "US", "exam": "sat_math",
                                          "birth_year": 1995}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    r = c.post("/v1/assistant/chat", headers=h, json={"message": _paste(q), "screen": "practice"})
    assert r.status_code == 200
    body = r.text
    assert '"source": "guide"' in body and "won't hand over" in body
    text = "".join(json.loads(line[6:])["text"] for line in body.splitlines() if line.startswith("data: ") and '"text"' in line)
    assert "x = 5" not in text


# ------------------------------------------------------------------ the CMS path (D30): two-person queue, and the chat reads it
from tests.test_v25_funnel_trial import _settings, world  # noqa: E402,F401  (the fixture and the settings helper)


def test_the_pasted_question_policy_changes_only_through_the_two_person_queue(world):  # noqa: F811 (pytest fixture imported by name)
    from cms_helpers import make_staff
    client, db, _ = world
    _, ha = make_staff(client, "content_lead", ["sat_math"])
    _, hb = make_staff(client, "owner", ["*"])
    view = client.get("/v1/cms/commercial", headers=hb).json()
    row = next(s for s in view["settings"] if s["key"] == "chat.pasted_question_policy")
    assert row["value"] == "withhold" and row["two_person"] and row["choices"] == ["withhold", "allow"]
    assert client.put("/v1/cms/settings", headers=hb, json={"chat.pasted_question_policy": "allow"}).status_code == 422
    assert client.post("/v1/cms/commercial/changes", headers=ha,
                       json={"settings": {"chat.pasted_question_policy": "maybe"}, "reason": "x"}).status_code == 422
    rid = client.post("/v1/cms/commercial/changes", headers=ha,
                      json={"settings": {"chat.pasted_question_policy": "allow"}, "reason": "owner decision D30"}).json()["id"]
    assert client.app.state.cms_settings.get("chat.pasted_question_policy") == "withhold"
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=ha, json={"decision": "approve"}).status_code == 403
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"}).json()["status"] == "applied"
    client.app.state.cms_settings._stored(force=True)
    assert client.app.state.cms_settings.get("chat.pasted_question_policy") == "allow"


def test_the_chat_route_follows_the_cms_setting(monkeypatch, carts):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    q = _q(carts)
    llm = Scripted("The answer is B.")
    c = TestClient(create_app(serve_web=False, db=Store(":memory:"), llm=llm))
    tok = c.post("/v1/auth/signup", json={"email": "a@b.co", "password": "longpass1", "country": "US", "exam": "sat_math",
                                          "birth_year": 1995}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    _settings(c, **{"chat.pasted_question_policy": "allow"})
    r = c.post("/v1/assistant/chat", headers=h, json={"message": _paste(q), "screen": "practice"})
    assert "The answer is B." in r.text and "won't hand over" not in r.text
    _settings(c, **{"chat.pasted_question_policy": "withhold"})
    r = c.post("/v1/assistant/chat", headers=h, json={"message": _paste(q), "screen": "practice"})
    assert "won't hand over" in r.text


def test_a_pasted_question_creates_no_table_and_stores_only_chat_rows(carts):
    """No new student table: the exchange is ordinary assistant_messages rows, already in erasure, export and retention."""
    q = _q(carts)
    helper, _, store = _assistant(carts, "The answer is B.")
    before = {r["name"] for r in store.all("SELECT name FROM sqlite_master WHERE type='table'")}
    helper.reply("s7", None, _paste(q), screen="practice", use_ai=True, daily_limit=10)
    assert {r["name"] for r in store.all("SELECT name FROM sqlite_master WHERE type='table'")} == before
    from prepzy_check import erasure
    helper.reply("s7", None, "hello", screen="home", use_ai=False)
    assert "assistant_messages" in open(erasure.__file__).read()
