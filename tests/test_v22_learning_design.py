"""Round 2: learning-design fields on items (CMS). Every field is validated when the item is parsed, and every
field changes what the engine or the CMS does; none is decoration."""
import dataclasses
import hashlib
import json

import pytest

from prepzy_check.cartridge import CartridgeError, load_all
from prepzy_check.cms_common import content_hash
from prepzy_check.cms_content import validate_item
from prepzy_check.db import Store
from prepzy_check.learning import Clock, Learning
from test_learning_loop import M, Tick
from test_v22_episodes_repair import _mistake, _to_transfer


@pytest.fixture()
def carts():
    return load_all("cartridges", include_unserved=True)                  # fresh per test: tests below edit items in place


@pytest.fixture()
def L(carts):
    tick = Tick()
    eng = Learning(Store(":memory:"), carts, Clock(tick))
    eng.tick = tick
    return eng


def _raw(carts, qid="sat-psd-001"):
    cart = carts["sat_math"]
    q = cart.questions[qid]
    item = {k: v for k, v in dataclasses.asdict(q).items() if v not in (None, (), {}, [])}
    item["traps"] = [{k: v for k, v in t.items() if v not in (None, (), "")} for t in item.get("traps", [])]
    item["solution"] = list(q.solution)
    for k in ("givens",):
        if k in item:
            item[k] = list(item[k])
    item.pop("correct_choices", None)
    return cart, item


@pytest.mark.parametrize("learning, fragment", [
    ({"surprise": 1}, "unknown fields"),
    ({"prerequisites": ["no.such.skill"]}, "unknown skills"),
    ({"hints": []}, "1-4 hints"),
    ({"hints": ["a", "b", "c", "d", "e"]}, "1-4 hints"),
    ({"step_checkability": "partly"}, "must be one of"),
    ({"transfer_eligible": "yes"}, "true or false"),
    ({"cognitive_demand": "vibes"}, "must be one of"),
    ({"remediation_objective": ""}, "1-200 characters"),
])
def test_a_malformed_learning_block_is_rejected(carts, learning, fragment):
    cart, item = _raw(carts)
    item["learning"] = learning
    with pytest.raises(CartridgeError, match=fragment):
        cart.item_to_question(item)


def test_full_step_checkability_needs_givens_and_key_values(carts):
    cart, item = _raw(carts)
    item.pop("givens", None)
    item.pop("key_values", None)
    item["learning"] = {"step_checkability": "full"}
    with pytest.raises(CartridgeError, match="cannot check its steps"):
        cart.item_to_question(item)


def test_validation_reports_the_evidence_an_item_can_give(carts):
    cart, item = _raw(carts)
    skill = next(iter(cart.skills))
    item["learning"] = {"prerequisites": [skill], "remediation_objective": "Find the original price from the sale "
                        "price", "hints": ["What is 100% here?"], "cognitive_demand": "procedure"}
    v = validate_item(cart, item, item_id=item["id"])
    assert v["learning"]["design"]["prerequisites"] == [skill]
    assert v["learning"]["step_checkability"] == ("full" if item.get("givens") and item.get("key_values")
                                                  else "answer_only")
    assert v["learning"]["declared"] is False
    item["learning"]["step_checkability"] = "answer_only"
    v = validate_item(cart, item, item_id=item["id"])
    assert v["learning"] == {**v["learning"], "step_checkability": "answer_only", "declared": True}


def test_an_item_without_a_learning_block_keeps_its_content_hash(carts):
    q = carts["sat_math"].questions["sat-psd-001"]
    data = dataclasses.asdict(q)
    data.pop("provenance")
    data.pop("learning")
    old = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                                    default=str).encode()).hexdigest()
    assert content_hash(q) == old
    with_design = dataclasses.replace(q, learning={"cognitive_demand": "procedure"})
    assert content_hash(with_design) != old                   # a design change is a content change


def _design(carts, qid, **learning):
    cart = carts["sat_math"]
    cart.questions[qid] = dataclasses.replace(cart.questions[qid], learning=learning)
    return cart.questions[qid]


def test_authored_hints_replace_the_generic_ladder(L, carts):
    mid = _mistake(L, carts)
    q = _design(carts, "sat-psd-001", hints=["What is 100% in this question?", "Write the sale price as 0.8P."])
    ladder = [L.hint("s", mid, q.id)["hint"] for _ in range(4)]
    assert ladder[0].startswith("Watch for this:")
    assert ladder[1:] == ["What is 100% in this question?", "Write the sale price as 0.8P.",
                          "Write the sale price as 0.8P."]                  # the ladder ends on the last hint
    assert L.hint("s", mid, q.id)["of"] == 3


def test_answer_only_items_never_ask_for_worked_steps(L, carts):
    L.work_checker = lambda *_: "correct"
    q = carts["sat_math"].questions["sat-psd-001"]
    if not (q.givens and q.key_values):
        pytest.skip("the reference item is not step-checkable")
    assert L.needs_working(q)
    assert not L.needs_working(_design(carts, q.id, step_checkability="answer_only"))


def test_items_marked_not_for_transfer_are_never_served_as_transfer(L, carts):
    mid = _mistake(L, carts, "lin.move_term_keeps_sign")
    skill = L.mistake("s", mid)["skill"]
    for qid, q in list(carts["sat_math"].questions.items()):
        if q.skill == skill:
            _design(carts, qid, transfer_eligible=False)
    t = _to_transfer(L, mid)
    assert t is None or t.id not in carts["sat_math"].questions     # a generated question, or none at all


def test_a_mistake_shows_its_objective_and_what_it_builds_on(L, carts):
    cart = carts["sat_math"]
    origin = next(q for q in cart.questions.values() if any(t.misconception == M for t in q.traps))
    pre = next(s for s in cart.skills if s != origin.skill)
    _design(carts, origin.id, remediation_objective="Take the percentage of the right whole",
            prerequisites=[pre])
    mid = L.observe("s", "sat_math", origin, correct=False, response="x", misconception=M)["mistake"]["id"]
    m = L.mistake("s", mid)
    assert m["objective"] == "Take the percentage of the right whole"
    assert m["builds_on"] == [{"skill": pre, "name": cart.skills[pre]["name"]}]


def test_the_shipped_bank_still_parses(carts):
    assert all(q.learning is None or isinstance(q.learning, dict)
               for c in carts.values() for q in c.questions.values())
