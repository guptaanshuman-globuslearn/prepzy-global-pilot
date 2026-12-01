"""Skill attribution for off-bank SAT questions, measured on real SAT-style questions (v0.22.1).

Data: College Readiness Math Questions (The Learning Agency, CC BY 4.0), tests/fixtures/datasets. Before v0.22.1
fewer than half of the attributed skills were acceptable (precision 0.44-0.49), because any "=" fell back to
"linear equations in one variable". A wrong skill misfiles the student's mistake, so precision matters more than
coverage, and topics the cartridge has no skill for must get no skill."""
import json
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.offbank import suggest_skill

ROOT = Path(__file__).resolve().parents[1]
from prepzy_check.datasets import CRMQ_SKILLS as ACCEPT  # noqa: E402

ITEMS = [json.loads(x) for x in (ROOT / "tests/fixtures/datasets/crmq_skill_eval.jsonl").read_text().splitlines()]


@pytest.fixture(scope="module")
def sat():
    return load_all(str(ROOT / "cartridges"), include_unserved=True)["sat_math"]


def _score(items, cart):
    got = [(suggest_skill(i["question"], cart), ACCEPT[i["label"]]) for i in items]
    attributed = [(s, acc) for s, acc in got if s]
    right = sum(s in acc for s, acc in attributed)
    return right / len(attributed), right / len(got)


def test_every_label_in_the_dataset_is_mapped():
    assert {i["label"] for i in ITEMS} <= set(ACCEPT)


def test_attribution_precision_and_coverage_on_held_out_questions(sat):
    precision, coverage = _score(ITEMS[1::2], sat)       # held-out half; rules were tuned on the other half
    assert precision >= 0.75 and coverage >= 0.55, (precision, coverage)


def test_attribution_on_all_questions_is_well_above_the_old_rules(sat):
    precision, coverage = _score(ITEMS, sat)
    assert precision >= 0.80 and coverage >= 0.60, (precision, coverage)


@pytest.mark.parametrize("text", [
    "A researcher surveyed 200 students. Which conclusion is supported by the margin of error?",
    "A scatterplot shows the line of best fit y = 2x + 3. What is the predicted value?",
    "A cylinder has a radius of 3 and a height of 5. What is its volume?",
])
def test_topics_without_a_cartridge_skill_get_no_skill(sat, text):
    assert suggest_skill(text, sat) is None


@pytest.mark.parametrize("text,skill", [
    ("The height of a ball is modeled by h(t) = -16t^2 + 64t + 5. When does it land?", "quadratics"),
    ("If 3x + 5 = 20, what is the value of x?", "linear_equations_one_variable"),
    ("A bag has 3 red and 5 blue marbles. What is the probability of drawing red?", "probability"),
    ("Which expression is equivalent to (x + 2)(x - 3)?", "equivalent_expressions"),
    ("A circle has a radius of 5. What is its circumference?", "circles"),
    ("What is the solution to |2x - 5| = 3?", "nonlinear_functions"),
])
def test_clear_cases(sat, text, skill):
    assert suggest_skill(text, sat) == skill


# ---------------------------------------------------------------- importing the curated collection (drafts only)
from prepzy_check import datasets as ds  # noqa: E402


def _curated(tmp_path):
    def item(i, status, usable, rec, orig, ver, label="Percentages"):
        return {"internal_id": f"PZ-CRMQ-{i:04d}", "source": {"row": i, "idx": 900 + i}, "question": f"Q{i}: 20% of 50?",
                "choices": {"A": "5", "B": "10", "C": "15", "D": "20"}, "original_key": orig, "verified_key": ver,
                "review": {"status": status, "usable": usable, "note": None, "format_defects": []},
                "classification": {"domain": "Problem-Solving and Data Analysis", "skill": label, "task": "t"},
                "revision": {"recommended": rec}}
    data = {"items": [item(1, "ok", True, True, "B", "B"), item(2, "key_wrong", True, True, "C", "B"),
                      item(3, "no_correct_choice", False, False, "A", None), item(4, "ok", True, False, "B", "B"),
                      item(5, "ok", True, True, "B", "B", label="Area and volume")]}
    p = tmp_path / "curated.json"; p.write_text(json.dumps(data)); return p


def test_unlicensed_equation_set_is_refused_and_the_sat_set_is_registered():
    with pytest.raises(ds.LicenceError):
        ds.gate("hw_equations_60")
    assert ds.gate("crmq")["licence"] == "CC BY 4.0" and ds.gate("crmq")["attribution_required"]


def test_crmq_import_queues_only_recommended_usable_items_as_drafts(tmp_path, sat):
    items, stats = ds.import_crmq(_curated(tmp_path), "sat_math", sat.skills)
    assert stats == {"read": 5, "queued": 3, "excluded": 2, "skill_assigned": 2,
                     "excluded_reasons": {"not the recommended usable version": 2}}
    assert all(i["review_status"] == "draft" and i["provenance"]["attribution"].startswith("College Readiness")
               for i in items)
    fixed = next(i for i in items if i["provenance"]["internal_id"] == "PZ-CRMQ-0002")
    assert fixed["answer"] == {"choice": "B"} and fixed["provenance"]["original_key"] == "C"
    assert "corrected" in fixed["review_note"]
    nosk = next(i for i in items if i["provenance"]["internal_id"] == "PZ-CRMQ-0005")
    assert "skill" not in nosk and "assign a skill" in nosk["review_note"]


def test_queued_drafts_are_never_served_and_served_items_were_verified_by_code(tmp_path):
    from prepzy_check.cartridge import load_cartridge
    cart = load_cartridge(ROOT / "cartridges" / "sat_math", include_unserved=True)
    pending = {json.loads(x)["id"] for x in (ROOT / "cartridges/sat_math/review/crmq.jsonl").read_text().splitlines() if x.strip()}
    assert cart.questions and not (pending & set(cart.questions))
    served = [json.loads(x) for x in (ROOT / "cartridges/sat_math/imported/crmq.jsonl").read_text().splitlines() if x.strip()]
    # round 3: items the level audit retired (cartridges/sat_math/retired/level.json) are not served either
    retired = set(json.loads((ROOT / "cartridges/sat_math/retired/level.json").read_text())["retired_ids"])
    assert served and all(r["provenance"]["verified_by"] == "code" and (r["id"] in cart.questions or r["id"] in retired)
                          for r in served)
    assert not any(r["provenance"].get("human_verified") for r in served)
