"""Release checklist B9: no imported or crowd-sourced row (AQuA-RAT, crmq, ...) reaches a student unless its key is
proved by code AND a person approved it on record."""
from pathlib import Path

from prepzy_check import serve_gate
from prepzy_check.cartridge import Question, load_all, load_cartridge

ROOT = Path(__file__).resolve().parents[1] / "cartridges"


def _q(proof=None, **prov) -> Question:
    proof = proof or {}
    return Question(id="gre-quant-aqua-99999", exam="GRE", content_area="Arithmetic", skill="percents",
                    answer_format="multiple_choice_one", question="What is 2 + 2?",
                    answer={"choice": "B"}, choices={"A": "3", "B": "4", "C": "5", "D": "6", "E": "7"},
                    solution=("2 + 2 = 4",), difficulty="easy", provenance=prov or None, **proof)


def test_no_imported_row_is_served_without_proof_and_person():
    served = load_all(ROOT)
    seen = 0
    for cid, cart in served.items():
        approvals = serve_gate.human_approvals(cart.path)
        for qid, q in cart.questions.items():
            if not serve_gate.is_imported(q):
                continue
            seen += 1
            ok, _ = serve_gate.key_is_proved(q)
            assert ok and serve_gate._human_approved(q, approvals), f"{cid}: imported row {qid} is served"
    assert seen == 0  # today none is approved by a person; if one ever is, it must pass the asserts above


def test_imported_rows_are_present_but_held():
    # the rows exist on disk (so the test above is not vacuous) and every one is held by the gate
    counts = {}
    for cid in ("gmat_quant", "gre_quant", "sat_math"):
        full = load_cartridge(ROOT / cid, include_unserved=True)
        imported = {i: q for i, q in full.questions.items() if serve_gate.is_imported(q)}
        _, tiers = serve_gate.decide_with(serve_gate.human_approvals(ROOT / cid), imported)
        assert all(t["tier"] in (serve_gate.REVIEW, serve_gate.FAILED) for t in tiers.values())
        counts[cid] = len(imported)
    assert counts["gmat_quant"] > 50 and counts["gre_quant"] > 50 and counts["sat_math"] > 50


def test_gate_rules_for_imported_rows():
    two_ai = {"kind": "code", "gate": "auto_review", "confirmation_independent": True, "readers": [{}, {}]}
    q = _q(source="licensed", dataset="aqua_rat", approval=two_ai)
    assert serve_gate.is_imported(q)
    assert serve_gate.classify(q, [], set())[0] == serve_gate.REVIEW            # two AI readers are not enough
    assert serve_gate.classify(q, [], {q.id})[0] == serve_gate.REVIEW           # a person without a code proof is not enough
    assert serve_gate.classify(_q(dataset="crmq"), [], {q.id})[0] == serve_gate.REVIEW
    proved = _q(proof={"givens": ("x = 2 + 2",), "key_values": {"x": 4}}, source="licensed", dataset="aqua_rat")
    assert serve_gate.key_is_proved(proved)[0]
    assert serve_gate.classify(proved, [], set())[0] == serve_gate.REVIEW       # a code proof without a person is not enough
    assert serve_gate.classify(proved, [], {proved.id})[0] == serve_gate.APPROVED  # both: may be served
