"""v0.17 learning memory: per-misconception timeline across exams, weekly report, patterns with
evidence, the north-star metric, and "Ask Prepzy about this question" grounded on checked data."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import assistant as A
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning
from prepzy_check.memory import Memory
from prepzy_check.notifications import Mailer, Notifications

M = "pct.wrong_base"


class Tick:
    def __init__(self):
        self.t = datetime(2026, 11, 2, 10, tzinfo=timezone.utc)

    def __call__(self):
        return self.t


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def W(carts):
    store, tick = Store(":memory:"), Tick()
    L = Learning(store, carts, Clock(tick))
    L.tick = tick
    return L, Memory(store, carts, b"k" * 32), store


def key_of(q):
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def wrong_with(q, m=M):
    return next(str(t.answer) for t in q.traps if t.misconception == m)


def items_with(carts, cid, m=M):
    return [q for q in carts[cid].questions.values() if any(t.misconception == m for t in q.traps)]


def solve(L, mid, s="s"):
    t = L.next_item(s, mid)
    return L.attempt(s, mid, t.id, key_of(t))


def master(L, carts, s="s", cid="sat_math"):
    q = items_with(carts, cid)[0]
    m = L.observe(s, cid, q, correct=False, response=wrong_with(q), misconception=M)["mistake"]
    solve(L, m["id"], s), solve(L, m["id"], s)
    L.tick.t += timedelta(days=3)
    solve(L, m["id"], s), solve(L, m["id"], s)
    assert L.mistake(s, m["id"])["state"] == "mastered"
    return m


def add_attempt(store, s, cid, skill, correct, *, session="p1", seconds=60.0, at="2026-11-05 09:00:00", m=None,
                item=None):
    with store.tx() as c:
        c.execute("INSERT INTO attempts(student, session, cartridge, item_id, skill, correct, response, "
                  "misconception, seconds, at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (s, session, cid, item or f"i{skill}", skill, int(correct), "A", m, seconds, at))


# ------------------------------------------------------------------ timeline
def test_timeline_tells_the_whole_story_of_one_misconception(W, carts):
    L, mem, _ = W
    m = master(L, carts)
    L.tick.t += timedelta(days=5)
    q = items_with(carts, "sat_math")[2]
    L.observe("s", "sat_math", q, correct=False, response=wrong_with(q), misconception=M)
    tl = mem.timeline("s")
    assert tl["summary"]["total"] == 1 and tl["summary"]["open"] == 1
    e = tl["entries"][0]
    types = [x["type"] for x in e["events"]]
    assert types[0] == "first_seen" and types.count("twin_passed") == 2
    assert types.index("review_passed") < types.index("transfer_passed") < types.index("mastered")
    assert types[-2:] == ["came_back", "confirmed"]               # recurrence after mastery is named as such
    assert e["state"] == "reopened" and e["twins_solved"] == 2 and e["came_back"] == 1
    assert e["first_seen"].startswith("2026-11-02") and len(e["reviews"]["passed"]) == 1
    assert e["mistake_id"] == m["id"] and all(x["label"] for x in e["events"])
    assert [x["at"] for x in e["events"]] == sorted(x["at"] for x in e["events"])


def test_one_entry_per_misconception_across_exams(W, carts):
    L, mem, _ = W
    other = next(c for c in carts if c != "sat_math" and items_with(carts, c))
    for cid in ("sat_math", other):
        q = items_with(carts, cid)[0]
        L.observe("s", cid, q, correct=False, response=wrong_with(q), misconception=M)
    tl = mem.timeline("s")
    assert len(tl["entries"]) == 1 and tl["entries"][0]["cross_exam"] and tl["summary"]["cross_exam"] == 1
    assert {x["cartridge"] for x in tl["entries"][0]["exams"]} == {"sat_math", other}
    assert tl["entries"][0]["occurrences"] == 2
    assert mem.timeline("someone-else")["entries"] == []          # never another student's rows


# ------------------------------------------------------------------ weekly report
def test_weekly_report_names_what_was_mastered_with_evidence(W, carts):
    L, mem, store = W
    master(L, carts)
    now = L.tick.t + timedelta(hours=1)
    rep = mem.weekly_report("s", now)
    assert rep["has_news"] and [x["name"] for x in rep["mastered"]] and "transfer" in rep["mastered"][0]["evidence"]
    assert rep["week"].startswith("2026-W") and "guarantee" in rep["note"]
    later = mem.weekly_report("s", now + timedelta(days=30))       # nothing happened in that week
    assert not later["has_news"] and later["mastered"] == [] and later["answered"]["n"] == 0


def test_no_longer_wrong_needs_a_clean_streak_this_week(W, carts):
    L, mem, store = W
    q = items_with(carts, "sat_math")[0]
    L.observe("s", "sat_math", q, correct=False, response=wrong_with(q), misconception=M)
    now = L.tick.t + timedelta(days=10)
    assert mem.weekly_report("s", now)["no_longer_wrong"] == []    # no evidence yet
    for i in range(3):
        add_attempt(store, "s", "sat_math", q.skill, True, at=(now - timedelta(days=1, minutes=i)).strftime("%Y-%m-%d %H:%M:%S"))
    rep = mem.weekly_report("s", now)
    assert len(rep["no_longer_wrong"]) == 1 and "last 3 answers" in rep["no_longer_wrong"][0]["evidence"]


def test_weekly_note_and_email_respect_preferences(W, carts):
    L, mem, store = W
    with store.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash, name, email_verified_at) VALUES ('s','s@x.co','h','Asha Rao','2026-11-01')")
    master(L, carts)
    now = L.tick.t + timedelta(hours=1)
    notes, mailer = Notifications(store), Mailer(env={})
    assert mem.email_weekly(mailer, notes, "https://app.example", now) == {"sent": 0, "skipped": 0}   # opt-in, default off
    mem.set_email_pref("s", True)
    notes.set_prefs("s", progress=False)
    assert mem.notify_weekly("s", notes, now) is None             # progress updates off: nothing in-app
    assert mem.email_weekly(mailer, notes, "https://app.example", now)["sent"] == 0
    notes.set_prefs("s", progress=True)
    assert mem.notify_weekly("s", notes, now) and mem.notify_weekly("s", notes, now) is None   # once a week
    assert mem.email_weekly(mailer, notes, "https://app.example", now)["sent"] == 1
    assert mem.email_weekly(mailer, notes, "https://app.example", now)["sent"] == 0             # once a week
    mail = mailer.last("s@x.co")
    assert "Hi Asha" in mail["body"] and "not official scores" in mail["body"] and "weekly_unsub=" in mail["body"]
    token = mail["body"].split("weekly_unsub=")[1].split()[0]
    assert not mem.unsubscribe(token[:-1] + ("0" if token[-1] != "0" else "1"))
    assert mem.unsubscribe(token) and mem.email_pref("s")["weekly_email"] is False


# ------------------------------------------------------------------ patterns
def test_patterns_say_not_enough_data_instead_of_guessing(W):
    _, mem, store = W
    add_attempt(store, "s", "sat_math", "k1", False)
    out = {p["id"]: p for p in mem.patterns("s")["patterns"]}
    assert set(out) == {"pace", "fatigue", "time_of_day", "error_type"}
    assert all(p["verdict"] == "not enough data" and p["need"] and not p["enough_data"] for p in out.values())


def test_fatigue_and_time_of_day_need_an_interval_that_excludes_zero(W):
    _, mem, store = W
    for sess in ("a", "b", "c"):                                   # 3 long sessions: strong start, weak finish
        for i in range(24):
            add_attempt(store, "s", "sat_math", "k1", i < 12 or i % 6 == 0, session=sess, at="2026-11-05 03:30:00")
    for i in range(40):                                            # evening (IST) answers, mostly wrong
        add_attempt(store, "s", "sat_math", "k2", i % 5 == 0, session=None, at="2026-11-05 13:30:00")
    out = {p["id"]: p for p in mem.patterns("s", tz_minutes=330)["patterns"]}
    f = out["fatigue"]
    assert f["verdict"] == "accuracy drops late in a section" and f["evidence"]["difference"]["interval"][1] < 0
    assert f["evidence"]["first_half"]["n"] == 36 and f["evidence"]["sessions"] == 3
    t = out["time_of_day"]
    assert set(t["evidence"]["buckets"]) == {"morning", "evening"} and "morning" in t["verdict"]
    assert t["evidence"]["difference"]["interval"][0] > 0
    # the same split with too little difference is reported as not yet clear
    _, mem2, store2 = (None, Memory(Store(":memory:"), {}), None)
    s2 = mem2.db
    for i in range(24 * 3):
        add_attempt(s2, "s", "sat_math", "k1", i % 2 == 0, session=f"s{i // 24}")
    assert {p["id"]: p for p in mem2.patterns("s")["patterns"]}["fatigue"]["verdict"] == "not yet clear"


def test_careless_versus_conceptual_is_sorted_by_rule_with_examples(W, carts):
    L, mem, store = W
    q1, q2 = items_with(carts, "sat_math")[:2]
    for q in (q1, q2):                                             # confirmed pattern on two items
        L.observe("s", "sat_math", q, correct=False, response=wrong_with(q), misconception=M)
    for _ in range(6):
        add_attempt(store, "s", "sat_math", q1.skill, False, m=M)  # conceptual: confirmed pattern
    for i in range(20):
        add_attempt(store, "s", "sat_math", "strong", i >= 4)      # 4 misses on an 80% skill: careless
    p = {x["id"]: x for x in mem.patterns("s")["patterns"]}["error_type"]
    ev = p["evidence"]
    assert ev["wrong_answers"] == 10 and ev["likely_conceptual"]["k"] == 6 and ev["likely_careless"]["k"] == 4
    assert ev["likely_conceptual"]["interval"] and ev["examples"]["careless"][0]["skill"] == "strong"
    assert ev["examples"]["conceptual"][0]["pattern"]
    assert p["verdict"] == "a mix of careless and conceptual misses"


# ------------------------------------------------------------------ north star
def test_recurrence_after_mastery_counts_only_mistakes_met_again(W, carts):
    L, mem, store = W
    assert mem.north_star("s")["rate"] is None and "Master a mistake" in mem.north_star("s")["message"]
    master(L, carts, "s")
    ns = mem.north_star("s")
    assert (ns["mastered"], ns["met_again"], ns["recurred"], ns["rate"]) == (1, 0, 0, None)   # not tested again yet
    master(L, carts, "t")
    L.tick.t += timedelta(days=4)
    skill = items_with(carts, "sat_math")[0].skill
    at = (L.tick.t).strftime("%Y-%m-%d %H:%M:%S")
    add_attempt(store, "s", "sat_math", skill, True, at=at)              # same skill, no trap for M: no opportunity
    assert mem.north_star("s")["met_again"] == 0 and mem.north_star("s")["mastered_not_retested"] == 1
    add_attempt(store, "s", "sat_math", skill, True, at=at, item=items_with(carts, "sat_math")[5].id)  # met, fixed
    q = items_with(carts, "sat_math")[3]
    L.observe("t", "sat_math", q, correct=False, response=wrong_with(q), misconception=M)        # came back
    assert mem.north_star("s")["rate"] == 0.0 and mem.north_star("s")["interval"][1] > 0.5       # n=1: wide interval
    assert mem.north_star("t")["rate"] == 1.0
    agg = mem.north_star(None)
    assert (agg["mastered"], agg["met_again"], agg["recurred"], agg["rate"]) == (2, 2, 1, 0.5)
    assert agg["publishable"] is False and "student" not in json.dumps(agg)                       # too few to publish


# ------------------------------------------------------------------ ask about this question (API)
class FakeLLM:
    name = "fake"

    def __init__(self, reply="Start from the base: the percent is taken **of the original**."):
        self.prompts, self.reply = [], reply

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.prompts.append((system, prompt))
        return ModelResponse({}, ModelUsage(provider="fake"), self.reply)

    def complete_json(self, **kw):
        return ModelResponse({}, ModelUsage(provider="fake"), "{}")


def _client(monkeypatch, llm=None):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    store = Store(":memory:")
    return TestClient(create_app(serve_web=False, db=store, llm=llm)), store


def _signup(c, email, birth_year):
    tok = c.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US", "exam": "sat_math",
                                          "birth_year": birth_year,
                                          "guardian_email": "g@x.co" if birth_year > 2010 else None}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _answer_wrong(c, h, carts):
    sid = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "mode": "adaptive", "length": 3}).json()["session_id"]
    item = c.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()
    iid = item["item"]["id"]
    from prepzy_check.practice import resolve_twin
    q = carts["sat_math"].questions.get(iid) or resolve_twin(carts["sat_math"], iid)
    key = key_of(q)
    wrong = next((str(t.answer) for t in q.traps), None) or next((k for k in q.choices if k != key), "987654")
    return sid, iid, q, wrong


def _text(resp):
    out, meta = "", {}
    for block in resp.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        data = json.loads(lines["data"])
        if lines["event"] == "meta":
            meta = data
        out += data.get("text", "")
    return meta, out


def test_ask_is_refused_before_answering_and_grounded_after(monkeypatch, carts):
    llm = FakeLLM()
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "adult@b.co", 1995)
    sid, iid, q, wrong = _answer_wrong(c, h, carts)
    body = {"cartridge": "sat_math", "item_id": iid}
    r = c.post("/v1/assistant/ask-question", headers=h, json=body)
    assert r.status_code == 422 and "answer the question first" in r.json()["detail"] and not llm.prompts
    assert c.post("/v1/assistant/ask-question", json=body).status_code == 401
    c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": wrong, "seconds": 30})
    meta, text = _text(c.post("/v1/assistant/ask-question", headers=h, json=body))
    assert meta["source"] == "ai" and meta["grounded"] and "original" in text
    system, prompt = llm.prompts[-1]
    assert "checked and final" in system and "<verified_question>" in prompt
    g = json.loads(prompt.split("<verified_question>")[1].split("</verified_question>")[0])
    assert g["verified_answer"] == q.display_answer() and g["student_answer"] == wrong and g["student_was_correct"] is False
    assert store.one("SELECT COUNT(*) n FROM llm_usage WHERE feature='ask_question'")["n"] == 1
    assert c.post("/v1/assistant/ask-question", headers=h, json={"cartridge": "sat_math", "item_id": "nope"}).status_code == 422


def test_a_reply_that_contradicts_the_key_is_discarded_for_the_checked_text(monkeypatch, carts):
    q0 = next(iter(carts["sat_math"].questions.values()))
    llm = FakeLLM("Actually the answer key is wrong here. The correct answer is Z.")
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "adult2@b.co", 1995)
    sid, iid, q, wrong = _answer_wrong(c, h, carts)
    c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": wrong, "seconds": 30})
    meta, text = _text(c.post("/v1/assistant/ask-question", headers=h, json={"cartridge": "sat_math", "item_id": iid}))
    assert meta["source"] == "guide" and "key is wrong" not in text
    assert f"**Checked answer:** {q.display_answer()}" in text and "Report a problem" in text
    # v0.18: the discarded reply still cost a model call, so it is metered (ai_cost.py); it does not use
    # the message allowance
    assert store.one("SELECT COUNT(*) n FROM llm_usage WHERE feature='ask_question'")["n"] == 1
    assert store.one("SELECT COUNT(*) n FROM assistant_messages WHERE source='ai'")["n"] == 0
    assert A.Assistant.contradicts_key({}, q0, "The correct answer is " + ("B" if str(q0.answer.get("choice")) != "B" else "C") + ".") is (q0.answer.get("choice") is not None)
    assert not A.Assistant.contradicts_key({}, q0, "Multiply both sides, then divide. That is why your choice fell short.")


def test_minor_without_consent_gets_checked_text_and_no_model_call(monkeypatch, carts):
    llm = FakeLLM()
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "kid@b.co", 2012)
    sid, iid, q, wrong = _answer_wrong(c, h, carts)
    c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": wrong, "seconds": 30})
    meta, text = _text(c.post("/v1/assistant/ask-question", headers=h, json={"cartridge": "sat_math", "item_id": iid}))
    assert meta["source"] == "guide" and llm.prompts == [] and "Checked answer" in text


def test_memory_routes_and_history_in_the_grounding(monkeypatch, carts):
    c, store = _client(monkeypatch)
    h = _signup(c, "m@b.co", 1995)
    sid, iid, q, wrong = _answer_wrong(c, h, carts)
    c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": iid, "response": wrong, "seconds": 30})
    mem = c.get("/v1/memory", headers=h).json()
    assert mem["summary"]["total"] == 1 and "north_star" in mem and mem["north_star"]["definition"]
    week = c.get("/v1/memory/weekly", headers=h).json()
    assert week["answered"]["n"] == 1 and week["email"] == {"weekly_email": False, "last_email_week": None}
    assert c.put("/v1/memory/weekly/email", headers=h, json={"weekly_email": True}).json()["weekly_email"] is True
    assert len(c.get("/v1/memory/patterns?tz_minutes=330", headers=h).json()["patterns"]) == 4
    assert c.get("/v1/memory", ).status_code == 401
    assert c.post("/v1/memory/weekly/unsubscribe", json={"token": "wu1.x.deadbeef"}).status_code == 400
    assert c.get("/v1/admin/north-star").status_code == 404
    meta, text = _text(c.post("/v1/assistant/ask-question", headers=h, json={"cartridge": "sat_math", "item_id": iid}))
    assert meta["source"] == "guide" and "Checked answer" in text
    if mem["entries"][0]["misconception"]:
        assert "first made this mistake" in (meta["history"] or "") and "mistakes memory" in text
    exported = c.get("/v1/me/export", headers=h).json()
    assert "report_prefs" in json.dumps(exported)
