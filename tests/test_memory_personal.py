"""Backlog section 5 (memory and personalisation): mastery with confidence, mistake type, pace per skill and input
habit (display only), the student's own view of what Prepzy remembers, and reset behind the memory_reset flag."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from prepzy_check import erasure
from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.flags import DEFAULTS, Flags
from prepzy_check.personal import FLAG_RESET, FLAG_SPACING, FLAG_TODAY, Personal, confidence_label
from prepzy_check.skill_profile import ProfileStore

CID = "sat_math"


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges")


def add(store, student, skill, correct, seconds=60.0, misconception=None, cid=CID, at=None):
    with store.tx() as c:
        c.execute("INSERT INTO attempts(student, cartridge, item_id, skill, correct, response, misconception, seconds"
                  + (", at" if at else "") + ") VALUES (?,?,?,?,?,?,?,?" + (",?" if at else "") + ")",
                  (student, cid, f"i{skill}{correct}{seconds}", skill, int(correct), "x", misconception, seconds,
                   *([at] if at else [])))


def test_new_flags_are_off_by_default_and_an_unconfigured_store_serves_nobody():
    flags = Flags(Store(":memory:"))
    for name in (FLAG_SPACING, FLAG_TODAY, FLAG_RESET):
        assert DEFAULTS[name]["on"] is False and DEFAULTS[name]["percent"] == 0
        assert flags.enabled(name, "anyone") is False


# ------------------------------------------------------------------ 1. mastery with confidence
def test_mastery_comes_with_an_interval_and_the_number_of_answers(carts):
    store = Store(":memory:")
    skill = next(iter(carts[CID].skills))
    for _ in range(3):
        add(store, "a", skill, True)
    P = Personal(store, carts)
    s = P.skills("a")[0]
    assert s["answers"] == 3 and s["correct"] == 3 and s["mastery"] == 1.0
    assert s["interval"][1] == 1.0 and s["interval"][0] < 0.5           # 3 of 3 is not certainty
    assert s["confidence"] == "early guess"
    for i in range(27):
        add(store, "a", skill, i % 3 != 0)
    s = P.skills("a")[0]
    assert s["answers"] == 30 and s["confidence"] == "steady"
    assert s["interval"][0] < s["mastery"] < s["interval"][1] and s["interval"][1] - s["interval"][0] < 0.4
    assert confidence_label(8, [0.2, 0.7]) == "some evidence"


# ------------------------------------------------------------------ 3. pace per skill
def test_pace_is_against_the_exams_time_per_question(carts):
    store = Store(":memory:")
    skills = list(carts[CID].skills)
    for _ in range(3):
        add(store, "a", skills[0], True, seconds=30)      # about a third of SAT's ~95 s
        add(store, "a", skills[1], True, seconds=150)
    add(store, "a", skills[2], True, seconds=90)
    by = {s["skill"]: s["pace"] for s in Personal(store, carts).skills("a")}
    assert by[skills[0]]["label"] == "well under exam pace" and by[skills[0]]["expected_seconds"] == 95
    assert by[skills[1]]["label"] == "slower than exam pace"
    assert by[skills[2]]["label"] == "not enough timed answers" and by[skills[2]]["ratio"] is None


# ------------------------------------------------------------------ 2. mistake type
def _trap(carts, error_type):
    from prepzy_check import misconceptions as mc
    for q in carts[CID].questions.values():
        for t in q.traps:
            m = mc.get(t.misconception) if t.misconception else None
            if m is not None and m.error_type == error_type:
                return q.skill, m.id
    pytest.skip(f"no {error_type} trap in {CID}")


def test_mistake_type_from_existing_signals(carts):
    store = Store(":memory:")
    P = Personal(store, carts)
    s_concept, m_concept = _trap(carts, "concept")
    s_slip, m_slip = _trap(carts, "slip")
    s_read, m_read = _trap(carts, "misread")
    add(store, "a", s_concept, False, misconception=m_concept)
    add(store, "a", s_slip, False, misconception=m_slip)
    add(store, "a", s_read, False, misconception=m_read)
    other = next(s for s in carts[CID].skills if s not in (s_concept, s_slip, s_read))
    for _ in range(5):
        add(store, "a", other, True)
    add(store, "a", other, False, seconds=20)               # rushed, on a skill the student knows
    t = P.mistake_types("a")
    assert t["counts"]["concept_gap"] == 1 and t["counts"]["procedural_slip"] == 1
    assert t["counts"]["careless_reading"] == 1 and t["counts"]["time_pressure"] == 1
    assert t["wrong_answers"] == 4
    rushed = next(r for r in t["recent"] if r["type"] == "time_pressure")
    assert any("under half" in x for x in rushed["signals"])
    # no trap and a skill the student mostly misses: a concept gap, by rule
    weak = [s for s in carts[CID].skills if s not in (s_concept, s_slip, s_read, other)][0]
    for _ in range(5):
        add(store, "b", weak, False)
    assert P.mistake_types("b")["counts"]["concept_gap"] == 5


def test_mistake_type_advice_is_shown_only_with_the_today_rules_flag(carts):
    store = Store(":memory:")
    add(store, "a", next(iter(carts[CID].skills)), False)
    assert Personal(store, carts).insights("a")["mistake_types"]["advice"] is None
    on = Personal(store, carts, lambda name, s: name == FLAG_TODAY)
    adv = on.insights("a")["mistake_types"]["advice"]
    assert set(adv) == {"concept_gap", "procedural_slip", "careless_reading", "time_pressure"}
    assert not any("score" in v.lower() for v in adv.values())


# ------------------------------------------------------------------ 4. input habit and friction
def test_input_habit_and_friction_are_the_students_own(carts):
    store = Store(":memory:")
    with store.tx() as c:
        for student, mode, verdict, n in (("a", "typed", "correct", 6), ("a", "typed", "no_answer", 2),
                                          ("a", "transcription:photo", "confirm_reading", 1),
                                          ("a", "transcription:photo", "incorrect", 1),
                                          ("a", "transcription:ink", "correct", 1), ("a", "guided", "correct", 9),
                                          ("b", "photo", "correct", 50)):
            c.execute("INSERT INTO check_outcomes(student, day, verdict, input_mode, n) VALUES (?,?,?,?,?)",
                      (student, "2026-12-01", verdict, mode, n))
    h = Personal(store, carts).input_habit("a")
    assert h["habit"] == "typed" and h["checks"] == 11                  # guided steps are not an input habit
    by = {m["mode"]: m for m in h["modes"]}
    assert by["typed"]["friction"] == 0.25 and by["photo"]["friction"] == 0.5 and by["pen"]["checks"] == 1
    assert "Only you see this" in h["definition"]


# ------------------------------------------------------------------ API: History payload, remembered, reset
@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "v" * 32)
    monkeypatch.delenv("PREPZY_ENV", raising=False)
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path / "p", b"profile-secret-for-memory-tests")
    client = TestClient(create_app(serve_web=False, db=db, store=profiles))
    return client, db


def student(client, email="m@example.test"):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US",
                                             "exam": "sat_math", "birth_year": 1995}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def practise(client, h, n=6):
    carts = client.app.state.cartridges
    sid = client.post("/v1/practice/sessions", headers=h, json={"cartridge": CID, "mode": "adaptive"}).json()
    for i in range(n):
        it = client.get(f"/v1/practice/sessions/{sid['session_id']}/next", headers=h).json()["item"]
        q = carts[CID].questions[it["id"]]
        trap = next((str(t.answer) for t in q.traps if t.misconception), "zzz")
        resp = trap if i % 2 else (sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value)
        client.post(f"/v1/practice/sessions/{sid['session_id']}/answer", headers=h,
                    json={"item_id": it["id"], "response": resp, "seconds": 40})


def set_flag(client, name, on):
    flags = client.app.state.cms.extras["feature_flags"]
    flags.update({name: {"on": on, "percent": 100 if on else 0}}, "staff-test")
    flags._read_at = 0.0


def test_history_payload_and_what_is_remembered(world):
    client, db = world
    _, h = student(client)
    practise(client, h)
    ins = client.get("/v1/memory/insights", headers=h).json()
    assert ins["skills"] and all("interval" in s and "answers" in s and "pace" in s for s in ins["skills"])
    assert ins["mistake_types"]["wrong_answers"] == 3
    rem = client.get("/v1/memory/remembered", headers=h).json()
    keys = {i["key"]: i for i in rem["items"]}
    assert keys["history"]["count"] == 6 and keys["history"]["cleared_by_reset"] is False
    assert keys["patterns"]["count"] >= 1 and rem["can_reset"] is False
    assert client.get("/v1/memory/insights").status_code == 401


def test_reset_is_off_by_default_then_clears_memory_and_keeps_history(world):
    client, db = world
    sid, h = student(client)
    practise(client, h)
    assert client.post("/v1/memory/reset", headers=h, json={"confirm": "RESET"}).status_code == 403
    set_flag(client, FLAG_RESET, True)
    assert client.get("/v1/memory/remembered", headers=h).json()["can_reset"] is True
    assert client.post("/v1/memory/reset", headers=h, json={"confirm": "yes"}).status_code == 422
    other_sid, oh = student(client, "other@example.test")
    practise(client, oh)
    before_other = db.one("SELECT COUNT(*) n FROM mistakes WHERE student=?", (other_sid,))["n"]
    r = client.post("/v1/memory/reset", headers=h, json={"confirm": "RESET"})
    assert r.status_code == 200, r.text
    assert r.json()["cleared"]["mistakes"] >= 1
    for t in ("mistakes", "learning_events", "remediation_episodes", "ability"):
        assert db.one(f"SELECT COUNT(*) n FROM {t} WHERE student=?", (sid,))["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM attempts WHERE student=?", (sid,))["n"] == 6       # history kept
    assert db.one("SELECT COUNT(*) n FROM mistakes WHERE student=?", (other_sid,))["n"] == before_other
    ins = client.get("/v1/memory/insights", headers=h).json()
    assert ins["skills"] == [] and ins["since"]
    assert client.get("/v1/memory/patterns", headers=h).json()["answers"] == 0
    # the ledger reconciliation never replays an answer from before the reset
    client.app.state.learning.reconcile(sid)
    assert db.one("SELECT COUNT(*) n FROM mistakes WHERE student=?", (sid,))["n"] == 0
    # the reset is the student's own data: exported, then erased with the account
    exp = erasure.export_student(db, None, sid)
    assert exp["tables"]["memory_resets"][0]["counts"]["mistakes"] >= 1
    erasure.erase_student(db, None, sid, b"s" * 32)
    assert db.one("SELECT COUNT(*) n FROM memory_resets WHERE student=?", (sid,))["n"] == 0


def test_new_tables_are_covered_by_erasure():
    assert erasure.COVERAGE["mistake_spacing"] == erasure.DELETE
    assert erasure.COVERAGE["memory_resets"] == erasure.DELETE
