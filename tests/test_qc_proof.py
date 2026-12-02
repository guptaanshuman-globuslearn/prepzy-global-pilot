"""Quantitative comparison keys are proved by code (qc_proof): A/B/C over the whole allowed set, D by two exact witnesses.
A wrong letter, a missing witness, an undefined quantity or a set the prover cannot settle is never proved, and the serve
gate serves a QC item only when its certificate proves its keyed letter."""
from __future__ import annotations

import dataclasses
import json
import random
from pathlib import Path

import pytest

from prepzy_check import qc_proof as P
from prepzy_check import serve_gate as G

pytestmark = pytest.mark.fast
ROOT = Path(__file__).resolve().parent.parent
mk = P.make_certificate


@pytest.mark.parametrize("cert,key,proved", [
    (mk(["x"], {}, ["x > 1"], "x", "1", "values", [{"x": "2"}]), "A", True),
    (mk(["x"], {}, ["x > 0"], "x", "1", "values", [{"x": "2"}]), "A", False),            # fails on (0, 1]
    (mk(["x"], {}, ["x >= 1"], "x", "1", "values", [{"x": "2"}]), "A", False),           # equal at the boundary
    (mk(["x"], {}, ["x > 0"], "x**2", "x", "values", [{"x": "2"}, {"x": "1/2"}]), "D", True),
    (mk(["x"], {}, ["x > 0"], "x**2", "x", "values", [{"x": "2"}, {"x": "3"}]), "D", False),  # same relation twice
    (mk(["x"], {}, ["x > 0"], "x**2", "x", "values", [{"x": "-2"}, {"x": "1/2"}]), "D", False),  # a witness breaks a given
    (mk(["x"], {}, ["x > 0"], "1/(x-1)", "0", "values", [{"x": "2"}]), "A", False),      # undefined at x = 1
    (mk(["x"], {}, ["x**2 == 4"], "x", "-3", "values", [{"x": "2"}]), "A", True),
    (mk(["x"], {}, ["x**2 == 4"], "x", "0", "values", [{"x": "2"}]), "A", False),
    (mk(["x"], {}, ["x == floor(x)", "2 < x < 9"], "x**2", "2*x", "values", [{"x": "3"}]), "A", True),
    (mk(["x"], {}, ["x == floor(x)", "0 < x < 4"], "x**2", "2*x", "values", [{"x": "3"}]), "A", False),
    (mk(["x", "y"], {}, ["x > y"], "x", "y", "values", [{"x": "2", "y": "1"}]), "A", False),  # no 2-variable real proof
    (mk(["y"], {"k": "3", "d": "2"}, ["y > 0", "y < 1/d"], "k*abs(1/y**2 - 1/y)", "k*(y - y**2)/y**3", "values",
        [{"y": "1/4"}]), "C", True),
    (mk([], {"a": "3"}, [], "a**2", "9", "values", [{}]), "C", True),
    (mk([], {"a": "3"}, [], "a**2", "9", "values", []), "C", False),                     # no witness: vacuity unchecked
    (mk(["x"], {}, ["x > 1", "x < 0"], "x", "0", "values", [{"x": "2"}]), "A", False),     # vacuous givens
])
def test_prove(cert, key, proved):
    ok, why = P.prove(cert, key)
    assert ok is proved, why


def test_every_wrong_letter_is_refused_on_the_saved_families():
    from prepzy_check import seed_gen_gre as S
    for raw in S.load_qc():
        spec = S.QCSpec(raw)
        for i in range(3):
            try:
                env = spec.sample(random.Random(f"t-{raw['name']}-{i}"))
                key = spec.key(env)
                cert = spec.certificate(env, key)
            except (S.QCError, ValueError):
                continue
            assert P.prove(cert, key)[0]
            for wrong in set("ABCD") - {key}:
                assert not P.prove(cert, wrong)[0], (raw["name"], key, wrong)


def test_a_certificate_cannot_run_code():
    for bad in ("__import__('os').system('true')", "x.__class__", "(lambda: 1)()", "open('f')"):
        assert not P.prove(mk(["x"], {}, ["x > 1"], bad, "1", "values", [{"x": "2"}]), "A")[0]


def _qc_question():
    from prepzy_check.cartridge import load_all
    full = load_all(ROOT / "cartridges", include_unserved=True)["gre_quant"]
    return next(q for q in full.questions.values() if q.answer_format == "quantitative_comparison"
                and isinstance(q.key_check, dict) and q.key_check.get("type") == "qc_proof")


def test_the_gate_serves_a_proved_qc_item_and_withholds_tampered_ones():
    q = _qc_question()
    assert G.key_is_proved(q)[0]
    key = next(iter(q.correct_choices))
    wrong = next(x for x in "ABCD" if x != key)
    assert not G.key_is_proved(dataclasses.replace(q, answer={"choice": wrong}))[0]
    assert not G.key_is_proved(dataclasses.replace(q, key_check=None))[0]
    swapped = dict(q.choices)
    swapped["A"], swapped["B"] = swapped["B"], swapped["A"]           # letters no longer mean what the proof proved
    assert not G.key_is_proved(dataclasses.replace(q, choices=swapped))[0]


def test_qc_items_are_served_for_gre_quant():
    from prepzy_check.cartridge import load_all
    served = load_all(ROOT / "cartridges")["gre_quant"].questions.values()
    qc = [q for q in served if q.answer_format == "quantitative_comparison"]
    assert len(qc) >= 100        # 2 Dec audit held 39 QC items whose solutions printed a product as two digits
    assert all(G.key_is_proved(q)[0] for q in qc)
    assert {next(iter(q.correct_choices)) for q in qc} == set("ABCD")


def test_materialised_qc_items_carry_certificates_and_no_repeated_number_sets():
    from prepzy_check.seed_gen_gre import QC_ITEMS, number_set
    rows = [json.loads(x) for x in QC_ITEMS.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert rows and all(r["key_check"]["type"] == "qc_proof" for r in rows)
    seen = {}
    for r in rows:
        k = (r["provenance"]["family"], tuple(number_set(r["question"])))
        assert k not in seen, (r["id"], seen.get(k))
        seen[k] = r["id"]
