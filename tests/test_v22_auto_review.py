"""The app reviews its own queue (v0.22.1): code verifies, a model only translates, no human step.

Each test uses a scripted translator, so nothing here calls a model."""
import json
from pathlib import Path


from prepzy_check import auto_review as ar
from prepzy_check.cartridge import load_cartridge

ROOT = Path(__file__).resolve().parents[1]


def _item(q, choices, key, iid="sat-math-crmq-9001", **kw):
    return {"id": iid, "question": q, "choices": choices, "answer": {"choice": key},
            "answer_format": "multiple_choice", "review_status": "draft",
            "provenance": {"source": "licensed", "dataset": "crmq", "licence_id": "CC BY 4.0:crmq"}, **kw}


def scripted(table):
    return lambda kind, q: table.get(kind)


def _verify2(item, t):
    return ar.verify_auto(item, t, t)          # the same scripted translation stands in for the confirmation


ar.verify_auto2 = _verify2


SAVINGS = "A savings account starts with \\$300 and gains \\$25 each week. After how many weeks will the balance reach \\$600?"
WEEKS = {"A": "8 weeks", "B": "12 weeks", "C": "24 weeks", "D": "30 weeks"}


def test_value_question_is_verified_when_code_lands_on_the_key():
    v = ar.verify_auto2(_item(SAVINGS, WEEKS, "B"), scripted({"value": {"givens": ["300 + 25*w = 600"], "unknown": "w"}}))
    assert v.status == "verified" and "12" in v.detail and v.method == "model_translation+sympy"


def test_a_wrong_key_is_contradicted_not_approved():
    v = ar.verify_auto2(_item(SAVINGS, WEEKS, "C"), scripted({"value": {"givens": ["300 + 25*w = 600"], "unknown": "w"}}))
    assert v.status == "contradicted" and "option B" in v.detail


def test_a_translation_that_invents_a_number_is_not_trusted():
    v = ar.verify_auto2(_item(SAVINGS, WEEKS, "B"), scripted({"value": {"givens": ["w = 12"], "unknown": "w"}}))
    assert v.status == "unverifiable" and "not in the question" in v.detail


def test_rounding_is_allowed_only_when_the_question_asks_for_it():
    q = "Solve 0.8x + 5 = 30 for x."
    ch = {"A": "29", "B": "20", "C": "31", "D": "4"}
    t = scripted({"value": {"givens": ["0.8*x + 5 = 30"], "unknown": "x"}})
    assert ar.verify_auto2(_item(q, ch, "C"), t).status == "unverifiable"           # 31.25 is not offered
    assert ar.verify_auto2(_item(q + " Round to the nearest whole number.", ch, "C"), t).status == "verified"


def test_two_choices_matching_the_computed_value_hold_the_item():
    q = "A pool holds 2500 gallons and loses 4 gallons a day. Which function gives the water W(d) after d days?"
    ch = {"A": "W(d) = (2500 - 4)d", "B": "W(d) = 2500 - 4d", "C": "W(d) = 2500 + 4d", "D": "W(d) = -4d + 2500"}
    v = ar.verify_auto2(_item(q, ch, "B"), scripted({"expression": {"kind": "equation", "target": ["W = 2500 - 4*d"]}}))
    assert v.status == "unverifiable" and "2 choices" in v.detail


def test_equivalent_expression_is_found_by_code():
    q = "A student multiplies (2x + 3)(x - 4) and then adds the product of (x + 1)(x - 2). Which expression is equivalent?"
    ch = {"A": "$3x^2 -9x -14$", "B": "$3x^2 -6x -14$", "C": "$3x^2 -6x -10$", "D": "$3x^2 -6x +10$"}
    t = scripted({"expression": {"kind": "expression", "target": ["(2*x + 3)*(x - 4) + (x + 1)*(x - 2)"]}})
    assert ar.verify_auto2(_item(q, ch, "B"), t).status == "verified"
    assert ar.verify_auto2(_item(q, ch, "A"), t).status == "contradicted"


def test_inequality_direction_and_systems_are_compared_by_code():
    q = ("A gym charges a \\$30 monthly fee plus \\$8 per class. Maya spends no more than \\$150 and attends at least 5 "
         "classes. Which system represents the number of classes c?")
    ch = {"A": "$8c + 30 \\le 150, c \\ge 5$", "B": "$8c \\le 150, c \\ge 5$", "C": "$8c + 30 \\ge 150, c \\ge 5$",
          "D": "$30c + 8 \\le 150, c \\ge 5$"}
    t = scripted({"expression": {"kind": "system", "target": ["8*c + 30 <= 150", "c >= 5"]}})
    assert ar.verify_auto2(_item(q, ch, "A"), t).status == "verified"


def test_interpretation_questions_are_held_without_a_human():
    q = "In C = 1.99 + 0.35t, what does 0.35 represent?"
    ch = {"A": "cost per hour", "B": "cost per day", "C": "cost per movie", "D": "fixed cost"}
    v = ar.verify_auto2(_item(q, ch, "B"), scripted({"expression": {"kind": "none"}, "value": {"givens": []}}))
    assert v.status == "unverifiable"


def test_no_translator_means_only_exact_solvers_run():
    assert ar.verify_auto(_item(SAVINGS, WEEKS, "B"), None).status == "unverifiable"


def test_percent_change_choices_keep_their_sign_and_are_numbers_of_percent():
    assert ar._choice_number("4% decrease")[0] == -4 and ar._choice_number("4% increase")[0] == 4
    assert ar._choice_number("20%")[0] == 20 and ar._choice_number("Rs.4,270")[0] == 4270


def test_run_approves_rejects_and_holds_with_no_human(tmp_path):
    import shutil
    shutil.copytree(ROOT / "cartridges" / "sat_math", tmp_path / "sat_math",
                    ignore=shutil.ignore_patterns("review"))
    (tmp_path / "sat_math" / "review").mkdir()
    rows = [_item(SAVINGS, WEEKS, "B", "sat-math-crmq-9001", skill="linear_functions"),
            _item(SAVINGS.replace("600", "1050"), WEEKS, "A", "sat-math-crmq-9002", skill="linear_functions"),
            _item("What does the slope represent in y = 2x + 1?", {"A": "a", "B": "b", "C": "c", "D": "d"}, "A",
                  "sat-math-crmq-9003", skill="linear_functions")]
    (tmp_path / "sat_math" / "review" / "crmq.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    table = {SAVINGS: {"givens": ["300 + 25*w = 600"], "unknown": "w"},
             SAVINGS.replace("600", "1050"): {"givens": ["300 + 25*w = 1050"], "unknown": "w"}}
    t = lambda kind, q: table.get(q) if kind == "value" else {"kind": "none"}  # noqa: E731
    cart = load_cartridge(tmp_path / "sat_math", include_unserved=True)
    stats = ar.run(tmp_path, "sat_math", cart, translate=t, confirm=t, workers=2)
    # the wrong-key item is HELD, not rejected: only the exact solvers may reject (calibration, docs/58)
    run_id = stats.pop("run_id")
    assert stats == {"queued": 3, "approved": 1, "rejected": 0, "held": 2, "refused": 0}
    runs = [json.loads(x) for x in (tmp_path / "sat_math" / "review" / "runs.ndjson").read_text().splitlines()]
    assert runs[-1]["run_id"] == run_id and runs[-1]["stats"]["approved"] == 1
    served = load_cartridge(tmp_path / "sat_math", include_unserved=True)
    assert "sat-math-crmq-9001" in served.questions and "sat-math-crmq-9002" not in served.questions
    log = [json.loads(x) for x in (tmp_path / "sat_math" / "review" / "decisions.jsonl").read_text().splitlines()]
    assert all(d["reviewer"] == ar.REVIEWER for d in log) and {d["decision"] for d in log} == {"approved"}
    prov = next(r for r in map(json.loads, (tmp_path / "sat_math" / "imported" / "crmq.jsonl").read_text().splitlines())
                if r["id"] == "sat-math-crmq-9001")
    assert prov["provenance"]["verified_by"] == "code" and "translation" in prov["provenance"]
    assert "human_verified" not in prov["provenance"]
    appr = prov["provenance"]["approval"]
    assert appr["kind"] == "code" and appr["human_verified"] is False and appr["sme_reviewed"] is False
    assert appr["run_id"] == run_id and appr["gates_version"] == ar.GATES_VERSION
    assert json.loads((tmp_path / "sat_math" / "review" / "held.json").read_text()).keys() == {"sat-math-crmq-9002", "sat-math-crmq-9003"}


def test_an_allowed_constant_cannot_be_the_answer_by_assignment():
    # 12 is an allowed constant (months), but "w = 12" is the model answering, not translating
    v = ar.verify_auto2(_item(SAVINGS, WEEKS, "B"), scripted({"value": {"givens": ["w = 12"], "unknown": "w"}}))
    assert v.status == "unverifiable"


def test_constraints_filter_solutions_and_ratios_and_signed_words_parse():
    q = "The power output is -0.5x^2 + 8x watts x hours after sunrise. After how many hours will it first be 24 watts?"
    ch = {"A": "6", "B": "4", "C": "8", "D": "12"}
    t = scripted({"value": {"givens": ["-0.5*x**2 + 8*x = 24", "x < 8"], "unknown": "x"}})
    assert ar.verify_auto2(_item(q, ch, "B"), t).status == "verified"
    assert ar._choice_number("3:2")[0] == ar._choice_number("1.5")[0]
    assert ar._choice_number("Decreases by \\$25,000")[0] == -25000



def test_one_translation_alone_never_decides():
    t = scripted({"value": {"givens": ["300 + 25*w = 600"], "unknown": "w"}})
    v = ar.verify_auto(_item(SAVINGS, WEEKS, "B"), t, None)
    assert v.status == "unverifiable" and "confirmation pass" in v.detail


def test_disagreeing_translations_hold_the_item():
    one = scripted({"value": {"givens": ["300 + 25*w = 600"], "unknown": "w"}})
    two = scripted({"value": {"givens": ["300 + 25*w = 900"], "unknown": "w"}})       # lands on C
    v = ar.verify_auto(_item(SAVINGS, WEEKS, "B"), one, two)
    assert v.status == "unverifiable" and "disagree" in v.detail


def test_two_roots_are_not_settled_by_guessing_the_positive_one():
    q = "An angle has tangent -1 and lies in the fourth quadrant. What is sin(theta)?"
    ch = {"A": "$1/\\sqrt{2}$", "B": "$-1/2$", "C": "$-1$", "D": "$-1/\\sqrt{2}$"}
    bare = scripted({"value": {"givens": ["2*s**2 = 1"], "unknown": "s"}})
    assert ar.verify_auto(_item(q, ch, "D"), bare, bare).status == "unverifiable"
    told = scripted({"value": {"givens": ["2*s**2 = 1", "s < 0"], "unknown": "s"}})
    assert ar.verify_auto(_item(q, ch, "D"), told, told).status == "verified"


def test_model_translations_alone_never_reject_only_hold(tmp_path):
    import shutil
    shutil.copytree(ROOT / "cartridges" / "sat_math", tmp_path / "sat_math", ignore=shutil.ignore_patterns("review"))
    (tmp_path / "sat_math" / "review").mkdir()
    row = _item(SAVINGS, WEEKS, "C", "sat-math-crmq-9101", skill="linear_functions")      # key wrong (answer B)
    (tmp_path / "sat_math" / "review" / "crmq.jsonl").write_text(json.dumps(row) + "\n")
    t = scripted({"value": {"givens": ["300 + 25*w = 600"], "unknown": "w"}, "expression": {"kind": "none"}})
    stats = ar.run(tmp_path, "sat_math", load_cartridge(tmp_path / "sat_math", include_unserved=True), translate=t, confirm=t, workers=1)
    assert stats["rejected"] == 0 and stats["held"] == 1 and stats["approved"] == 0
    assert "not proof enough" in json.loads((tmp_path / "sat_math" / "review" / "held.json").read_text())[row["id"]]
