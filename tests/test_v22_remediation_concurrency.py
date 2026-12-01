"""dev(7) review P1.1: two requests at once serve one question and record one answer."""
import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning
from test_learning_loop import Tick, key_of
from test_v22_episodes_repair import _mistake


@pytest.fixture(scope="module")
def carts():
    return load_all("cartridges", include_unserved=True)


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def test_two_simultaneous_requests_for_a_question_serve_one(L, carts, monkeypatch):
    mid = _mistake(L, carts)
    real, inner = L._choose, {}

    def racing(student, m):
        if "q" not in inner:                         # the other request runs to completion in between
            inner["q"] = True
            inner["q"] = L.next_item(student, m)
        return real(student, m)
    monkeypatch.setattr(L, "_choose", racing)
    outer = L.next_item("s", mid)
    assert outer.id == inner["q"].id
    assert L.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND kind LIKE 'served:%'",
                    (mid,))["n"] == 1


def test_the_same_answer_sent_twice_at_once_is_recorded_once(L, carts, monkeypatch):
    mid = _mistake(L, carts)
    q = L.next_item("s", mid)
    real, inner = L.next_step, {}

    def racing(row):
        if "r" not in inner:
            inner["r"] = True
            inner["r"] = L.attempt("s", mid, q.id, key_of(q))
        return real(row)
    monkeypatch.setattr(L, "next_step", racing)
    outer = L.attempt("s", mid, q.id, key_of(q))
    assert outer["correct"] and outer.get("duplicate") and not inner["r"].get("duplicate")
    assert L.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND kind LIKE 'attempt:remediation%'",
                    (mid,))["n"] == 1
    assert L.mistake("s", mid)["streak"] == 1
