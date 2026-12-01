"""Learning engine phase 1a (docs/learning-engine/01_CURRENT_ARCHITECTURE.md, findings E1-E6).

Mastery integrity (a failed review/transfer resets; each served item counts once), a truly append-only evidence
ledger, idempotent ingestion across retries, reconciliation of evidence lost between stored attempt and learning
event, and the corroboration policy for hinted answers."""
import json
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning
from test_learning_loop import M, Tick, items_with, key_of, wrong_with


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def confirmed(L, carts):
    a, b = items_with(carts, M, 2)
    L.observe("s", "sat_math", a, correct=False, response="x", misconception=M)
    return L.observe("s", "sat_math", b, correct=False, response="x", misconception=M)["mistake"]["id"]


def other_wrong(q):
    """A wrong choice that is NOT this pattern's trap (another trap, or no trap at all)."""
    return next(c for c in sorted(q.choices) if c not in q.correct_choices
                and not any(t.misconception == M and str(t.answer) == c for t in q.traps))


def to_review(L, mid):
    for _ in range(2):
        q = L.next_item("s", mid)
        assert L.attempt("s", mid, q.id, key_of(q))["counted"]
    assert L.mistake("s", mid)["state"] == "review_due"
    L.tick.t += timedelta(days=3, minutes=1)


def ledger(L):
    return [tuple(r) for r in L.db.all("SELECT * FROM learning_events ORDER BY id")]


# ---------------------------------------------------------------- E1: no retrying until a guess lands
def test_a_failed_delayed_review_sends_the_record_back_to_practising(L, carts):
    mid = confirmed(L, carts)
    to_review(L, mid)
    q = L.next_item("s", mid)
    r = L.attempt("s", mid, q.id, other_wrong(q))
    assert not r["correct"] and r["mistake"]["state"] == "practising" and r["mistake"]["streak"] == 0
    assert r["mistake"]["review_due"] is None and r["mistake"]["next_step"]["action"] == "twin"


def test_a_failed_transfer_check_sends_the_record_back_to_practising(L, carts):
    mid = confirmed(L, carts)
    to_review(L, mid)
    q = L.next_item("s", mid)
    assert L.attempt("s", mid, q.id, key_of(q))["mistake"]["state"] == "provisionally_mastered"
    t = L.next_item("s", mid)
    if t is None:
        pytest.skip("no transfer item for this skill in the bank")
    wrong = next(c for c in sorted(t.choices) if c not in t.correct_choices) if t.choices else "999999"
    r = L.attempt("s", mid, t.id, wrong)
    assert r["mistake"]["state"] in ("practising", "reopened") and r["mistake"]["mastered_at"] is None


# ---------------------------------------------------------------- E1b/E4: each served item counts once
def test_an_item_answered_wrongly_is_not_served_again_and_a_second_answer_is_replayed(L, carts):
    mid = confirmed(L, carts)
    q = L.next_item("s", mid)
    first = L.attempt("s", mid, q.id, other_wrong(q))
    assert not first["correct"]
    assert L.next_item("s", mid).id != q.id                         # the answered item is not re-served
    again = L.attempt("s", mid, q.id, key_of(q))                   # the "right" answer after seeing it
    assert again["duplicate"] and not again["correct"] and not again["counted"]
    assert L.mistake("s", mid)["streak"] == 0


def test_a_retried_correct_answer_counts_once(L, carts):
    mid = confirmed(L, carts)
    q = L.next_item("s", mid)
    assert L.attempt("s", mid, q.id, key_of(q))["counted"]
    retry = L.attempt("s", mid, q.id, key_of(q))
    assert retry["duplicate"] and L.mistake("s", mid)["streak"] == 1


def test_observe_with_the_same_idempotency_key_counts_once(L, carts):
    a, b = items_with(carts, M, 2)
    L.observe("s", "sat_math", a, correct=False, response="x", misconception=M, idem="attempt:1")
    r = L.observe("s", "sat_math", b, correct=False, response="x", misconception=M, idem="attempt:2")
    n = len(ledger(L))
    again = L.observe("s", "sat_math", b, correct=False, response="x", misconception=M, idem="attempt:2")
    assert again["duplicate"] and again["mistake"]["id"] == r["mistake"]["id"]
    assert len(ledger(L)) == n and again["mistake"]["occurrences"] == r["mistake"]["occurrences"]


# ---------------------------------------------------------------- E2: append-only ledger
def test_the_ledger_is_never_updated_and_attempts_are_linked_at_insert(L, carts):
    import inspect

    import prepzy_check.learning as learning
    assert "UPDATE learning_events" not in inspect.getsource(learning)
    mid = confirmed(L, carts)
    snapshot = ledger(L)
    to_review(L, mid)
    q = L.next_item("s", mid)
    L.attempt("s", mid, q.id, other_wrong(q))
    assert ledger(L)[:len(snapshot)] == snapshot                     # earlier rows are byte-for-byte unchanged
    wrong = L.db.all("SELECT mistake_id, context_mistake FROM learning_events WHERE kind LIKE 'attempt:%' "
                     "AND correct=0")
    assert all(r["mistake_id"] for r in wrong)


# ---------------------------------------------------------------- E6: hinted answers never corroborate
def test_a_hinted_wrong_answer_on_a_second_item_does_not_confirm(L, carts):
    a, b = items_with(carts, M, 2)
    L.observe("s", "sat_math", a, correct=False, response="x", misconception=M)
    m = L.observe("s", "sat_math", b, correct=False, response="x", misconception=M, independent=False)["mistake"]
    assert m["evidence"] == "suspected" and m["occurrences"] == 2
    m = L.observe("s", "sat_math", b, correct=False, response="x", misconception=M)["mistake"]
    assert m["evidence"] == "confirmed"                              # the same item answered on its own does


# ---------------------------------------------------------------- through the API: retries and reconciliation
@pytest.fixture()
def app(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    db = Store(":memory:")
    c = TestClient(create_app(serve_web=False, db=db))
    r = c.post("/v1/auth/signup", json={"email": "l@b.co", "password": "CorrectHorse9!", "birth_year": 1995}).json()
    return c, db, {"Authorization": f"Bearer {r['token']}"}, r["student_id"]


def test_one_logical_check_is_one_record_in_every_store_and_a_new_attempt_is_new(app):
    """dev(6) review P1: retrying one submission 3 times writes one attempts row, one learning event, one profile
    observation and one analytics event; the same working submitted later with a NEW key is a new attempt."""
    c, db, h, sid = app
    body = {"cartridge": "sat_math", "question_id": "sat-psd-001", "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B",
            "attempt_key": "attempt-key-0001"}
    first = c.post("/v1/check", headers=h, json=body).json()
    for _ in range(2):
        assert c.post("/v1/check", headers=h, json=body).json()["check_id"] == first["check_id"]
    def counts():
        return (db.one("SELECT COUNT(*) n FROM learning_events WHERE student=? AND kind='attempt:check'", (sid,))["n"],
                db.one("SELECT COUNT(*) n FROM attempts WHERE student=? AND item_id='sat-psd-001'", (sid,))["n"],
                db.one("SELECT COUNT(*) n FROM analytics_events WHERE event='answer_checked'")["n"],
                db.one("SELECT COALESCE(SUM(n), 0) n FROM usage WHERE student=? AND kind='check'", (sid,))["n"])
    once = counts()
    assert once[:2] == (1, 1) and once[2] <= 1 and once[3] == 1          # analytics only for adults who allow it
    c.post("/v1/check", headers=h, json=dict(body, attempt_key="attempt-key-0002"))
    again = counts()
    assert again[0] == 2 and again[1] == 2 and again[3] == 2
    m = c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"][0]
    assert m["occurrences"] == 2


def _practice_wrong(c, db, h, cart):
    q = next(q for q in cart.questions.values() if any(t.misconception == M for t in q.traps) and q.choices)
    sid = c.post("/v1/practice/sessions", headers=h, json={"cartridge": "sat_math", "length": 1}).json()["session_id"]
    with db.tx() as conn:
        conn.execute("UPDATE sessions SET items=? WHERE id=?", (json.dumps([q.id]), sid))
    c.get(f"/v1/practice/sessions/{sid}/next", headers=h)
    return sid, q


def test_a_lost_learning_event_is_replayed_once_by_reconciliation(app):
    c, db, h, student = app
    learning = c.app.state.learning
    cart = c.app.state.cartridges["sat_math"]
    sid, q = _practice_wrong(c, db, h, cart)
    real = learning.observe
    learning.observe = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("crash after the attempt was stored"))
    try:
        with pytest.raises(RuntimeError):
            c.post(f"/v1/practice/sessions/{sid}/answer", headers=h, json={"item_id": q.id, "response": wrong_with(q, M)})
    finally:
        learning.observe = real
    assert db.one("SELECT COUNT(*) n FROM attempts WHERE student=?", (student,))["n"] == 1
    assert db.one("SELECT COUNT(*) n FROM learning_events WHERE student=?", (student,))["n"] == 0
    listed = c.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"]
    assert [m["misconception"] for m in listed] == [M]               # repaired when the student looks
    assert learning.reconcile()["replayed"] == 0                     # and never twice
    assert db.one("SELECT COUNT(*) n FROM learning_events WHERE student=? AND kind='attempt:practice'",
                  (student,))["n"] == 1


def test_attempts_from_before_the_migration_are_never_replayed(carts):
    db = Store(":memory:")
    with db.tx() as conn:                                              # simulate a pre-0015 attempt
        conn.execute("DELETE FROM learning_ledger_meta")
        conn.execute("INSERT INTO sessions(id, student, cartridge, mode, length, items) VALUES "
                     "('old','s','sat_math','adaptive',1,'[]')")
        conn.execute("INSERT INTO attempts(student, session, cartridge, item_id, skill, correct) VALUES "
                     "('s','old','sat_math','sat-alg-001','linear_equations',0)")
        conn.execute("INSERT INTO learning_ledger_meta(name, value) SELECT 'reconcile_after_attempt', "
                     "CAST(MAX(id) AS TEXT) FROM attempts")
    assert Learning(db, carts).reconcile() == {"checked": 0, "replayed": 0, "skipped": 0}


# ---------------------------------------------------------------- phase 1b
def test_every_attempt_and_served_event_records_item_version_family_and_rules(L, carts):
    from prepzy_check.cms_common import content_hash
    from prepzy_check.learning import RULES_VERSION, _template
    mid = confirmed(L, carts)
    q = L.next_item("s", mid)
    L.attempt("s", mid, q.id, key_of(q))
    rows = L.db.all("SELECT kind, item_version, template_family, rule_version FROM learning_events "
                    "WHERE kind LIKE 'attempt:%' OR kind LIKE 'served:%'")
    assert rows and all(r["rule_version"] == RULES_VERSION and r["item_version"] and r["template_family"] for r in rows)
    served = next(r for r in rows if r["kind"].startswith("served:"))
    assert served["item_version"] == content_hash(q) and served["template_family"] == _template(q)


def test_a_pattern_resting_on_a_pulled_question_is_qualified_not_erased(L, carts):
    a, b = items_with(carts, M, 2)
    mid = L.observe("s", "sat_math", a, correct=False, response="x", misconception=M)["mistake"]["id"]
    with L.db.tx() as c:
        c.execute("INSERT INTO item_status(cartridge, item_id, state) VALUES ('sat_math', ?, 'pulled')", (a.id,))
    m = L.mistake("s", mid)
    assert m["under_review"] and "does not count against you" in m["evidence_note"]
    assert L.next_action("s", "sat_math")["type"] == "practice"          # never the next thing to fix
    assert len(L.timeline("s", mid)) >= 2                                # the history is kept
    with L.db.tx() as c:
        c.execute("UPDATE item_status SET state='live' WHERE item_id=?", (a.id,))
    assert not L.mistake("s", mid)["under_review"]                      # restored: counts again


def test_learning_state_labels_every_estimate_and_skills_show_open_patterns(app):
    c, db, h, sid = app
    c.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": "sat-psd-001",
                                        "working": "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"})
    st = c.get("/v1/learning/state", params={"cartridge": "sat_math"}, headers=h).json()
    pct = next(s for s in st["skills"] if s["skill"] == "percentages")
    assert pct["practice_estimate"]["model"].startswith("adaptive ability model")
    assert pct["mistake_patterns"] and pct["mistake_patterns"][0]["evidence"] in ("suspected", "confirmed")
    assert st["rules_version"] and "measure different things" in st["note"]
    sk = next(s for s in c.get("/v1/mastery", params={"cartridge": "sat_math"}, headers=h).json()
              if s["skill"] == "percentages")
    assert sk["open_patterns"] == 1 and sk["estimate"] == "practice"
