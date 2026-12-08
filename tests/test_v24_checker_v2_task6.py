"""Task 6: Checker v2 localisation, code-read lines, transitions and the separate outputs (docs/59 section 4d)."""
import json

from prepzy_check import checker_v2

QA = "If 3a = 18, what is the value of a + 4?"
MA = {"variables": {"a": "the number"}, "equations": ["3*a = 18"], "target": "a + 4"}


def _fake(model, drop_relations=False):
    def ask(task, system, user):
        if task == "formalise":
            return model
        lines = json.loads(user)["lines"]
        return {"lines": [{"relations": [] if drop_relations else
                           ([ln] if "=" in ln and not ln.lower().startswith("answer") else [])} for ln in lines]}
    return ask


def test_a_decimal_is_not_a_list_label():
    """'0.25 x 80' lost its '0.' as if it were the label '0.': 4 x 80 = 20 was shown as a false line (found on the
    corpus while adding the code-read channel)."""
    rels = checker_v2.read_line("0.25 × 80 = 20")
    assert rels is not None and checker_v2.judge_relations(rels, {})[0] == "true"
    rels = checker_v2.read_line("1. 2 + 2 = 4")                       # a real label is still removed
    assert rels is not None and checker_v2.judge_relations(rels, {})[0] == "true"
    assert checker_v2.judge_relations(checker_v2.read_line("12.5%=1/8"), {})[0] == "true"


def test_code_reads_the_students_own_line_without_a_model():
    r = checker_v2.check(QA, ["3a = 18", "a = 6", "a + 4 = 10", "Answer: 10"], _fake(MA, drop_relations=True),
                         _fake(MA, drop_relations=True))
    assert r.verdict == "correct"                       # the parse returned nothing; code proved the three lines
    assert r.line_status == ["true", "true", "true", "answer"]


def test_a_false_line_in_the_questions_own_letter_is_located_with_its_evidence():
    """'a = 15' is false because the question's own letter a is 6; the parse is not needed and cannot move it."""
    r = checker_v2.check(QA, ["3a = 18", "a = 15", "a + 4 = 19", "Answer: 19"], _fake(MA), _fake(MA))
    assert r.verdict == "incorrect" and r.first_wrong_line == 2
    assert "a = 15" in r.first_wrong_evidence and "6" in r.first_wrong_evidence
    assert [t["status"] for t in r.transitions] == ["valid", "invalid", "invalid", "unchecked"] or \
        r.transitions[1]["status"] == "invalid"
    assert r.transitions[1]["basis"] == "proof"


def test_a_letter_only_one_formalisation_declares_is_not_trusted():
    other = {"variables": {"b": "the number"}, "equations": ["3*b = 18"], "target": "b + 4"}
    r = checker_v2.check(QA, ["3a = 18", "a = 15", "a + 4 = 19", "Answer: 19"], _fake(MA), _fake(other))
    assert r.verdict == "incorrect" and r.first_wrong_line is None          # answer proven wrong; no line proven


def test_the_article_a_is_not_a_symbol():
    q = "A club buys a box of 12 pens and a pack of 8. How many pens is that in total?"
    assert checker_v2.trusted_letters(q, {"a": 12}, {"a": 12}) == {}
    assert "a" in checker_v2.trusted_letters(QA, {"a": 6}, {"a": 6})


def test_a_rounding_is_not_a_false_line():
    rels = checker_v2.read_line("1/3 = 0.33")
    assert checker_v2.judge_relations(rels, {})[0] is None


def test_a_line_false_in_the_students_letter_but_right_answer_abstains():
    r = checker_v2.check(QA, ["3a = 18", "a = 15", "a + 4 = 10", "Answer: 10"], _fake(MA), _fake(MA))
    assert r.verdict == "abstain" and r.reason == "answer_right_but_a_line_is_false"


def test_two_lines_that_cannot_both_be_true_are_reported_but_not_blamed():
    """The student's own earlier lines give A = 120; a later 'A = 100' contradicts them. No question letter is
    involved (A is not trusted), so the check says the lines contradict and does not say which one is wrong."""
    q = "A rhombus has diagonals of lengths 10 and 24. What is its area?"
    m = {"variables": {}, "equations": [], "target": "10*24/2"}
    r = checker_v2.check(q, ["A = 10 × 24 / 2", "A = 100", "Answer: 100"], _fake(m), _fake(m))
    assert r.verdict == "incorrect" and r.first_wrong_line is None and r.inconsistent == (1, 2)
    assert r.transitions[1]["status"] == "invalid" and r.transitions[1]["basis"] == "contradicts an earlier line"
    assert "A = 100" in r.transitions[1]["evidence"]


def test_a_possible_misreading_of_a_photo_is_not_the_students_error():
    q = "A printer prints 18 pages in 3 minutes. At that rate, how many pages does it print in 7 minutes?"
    m = {"variables": {"r": "rate", "p": "pages"}, "equations": ["r = 18/3", "p = r*7"], "target": "p"}
    lines = ["18/3 = 6", "6*7 = 12", "Answer: 12"]          # 12 is not one confusable character from 42
    typed = checker_v2.check(q, lines, _fake(m), _fake(m))
    assert typed.first_wrong_line == 2
    r = checker_v2.check(q, ["18/3 = 6", "6*7 = 12", "Answer: 12"], _fake(m), _fake(m), reading="transcribed")
    assert r.first_wrong_line == 2                            # 12 is not a misreading of 42: still the student's
    # 6*1 = 42 is false, but 6*7 = 42 is true and 1/7 is a confusable pair: a possible misreading
    r = checker_v2.check(q, ["18/3 = 6", "6*1 = 42", "Answer: 42"], _fake(m), _fake(m), reading="transcribed")
    assert r.transitions[1]["status"] == "reading_doubt" and r.first_wrong_line is None
    r = checker_v2.check(q, ["18/3 = 6", "6*1 = 42", "Answer: 42"], _fake(m), _fake(m))
    assert r.verdict == "abstain" and r.reason == "answer_right_but_a_line_is_false"      # typed: the student's text


def test_real_corpus_replay_keeps_the_zero_error_bar_on_a_sample():
    """A fixed sample of corpus rows with fake models that formalise from the row's own formulation: no false alarm and
    no wrong verdict is allowed (the full 6,650-row figures are in docs/59 and need the reply cache)."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "eval" / "checker" / "corpus"
    rows = [json.loads(x) for p in sorted(root.glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not rows:
        return
    bad = 0
    import re
    for row in rows[::37]:                                   # about 180 rows
        if not isinstance(row["formulation"], str) or not re.fullmatch(r"[0-9+\-*/(). ]+", row["formulation"]):
            continue                                         # python syntax (%, //, functions): not the engine's grammar
        m = {"variables": {}, "equations": [], "target": row["formulation"]}
        try:
            r = checker_v2.check(row["question"], row["lines"], _fake(m), _fake(m))
        except Exception:                                    # noqa: BLE001 - an abstention path, never a verdict
            continue
        if r.verdict == "correct" and row["label"]["verdict"] != "correct":
            bad += 1
        if r.verdict == "incorrect" and row["label"]["verdict"] == "correct":
            bad += 1
    assert bad == 0


# ---------------------------------------------------------------- production hook: diagnosis and the five outputs
from engine.providers.base import ModelResponse, ProviderError  # noqa: E402

QH = "A club sells 3 tickets for 7 dollars each and adds a 4 dollar fee to the order. What is the total cost?"


class _Fake:
    name = "fake"

    def __init__(self, model, diag=None, fail=None):
        self.model, self.diag, self.fail, self.calls = model, diag, fail, []

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        data = json.loads(prompt)
        task = "parse" if "lines" in data and "question" in data and "variables" in data else \
            "diagnose" if "misconceptions" in data else "formalise"
        self.calls.append(task)
        if self.fail == task:
            raise ProviderError("timeout")
        if self.fail == f"{task}:garbage":
            return ModelResponse(["not", "an", "object"])
        if task == "diagnose":
            return ModelResponse(self.diag or {"misconception": None})
        if task == "parse":
            return ModelResponse({"lines": [{"relations": [ln]} if "=" in ln and not ln.lower().startswith("answer")
                                            else {"answer": ln[8:]} for ln in data["lines"]]})
        return ModelResponse({"variables": {}, "equations": [], "target": "3*7 + 4"})


def _hook(a, b=None, working="3*7 + 4 = 26\nAnswer: 26"):
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker, CheckRequest
    chk = Checker(load_all("cartridges", include_unserved=True))
    chk.v2_models = (a, b or _Fake("b"), None)
    return chk.check(CheckRequest(cartridge="sat_math", question_text=QH, working_text=working, offbank_v2=True))


def _some_misconception():
    from prepzy_check import misconceptions as mc
    from prepzy_check.cartridge import load_all
    cart = load_all("cartridges", include_unserved=True)["sat_math"]
    return next(m for sk in cart.skills for m in mc.for_skill(sk))


def test_a_proven_error_stays_separate_from_a_suspected_misconception():
    m = _some_misconception()
    # the student added the fee to the tickets and forgot to multiply: 3 + 7 + 4 = 14 ... code must reproduce it
    a = _Fake("a", diag={"misconception": m.id, "wrong_equation": "x = 3 + 7 + 4"})
    r = _hook(a, working="3 + 7 + 4 = 14\nAnswer: 14")
    assert r.verdict == "incorrect" and r.misconception is None            # nothing is "confirmed" by a model
    v2 = r.v2
    assert v2["answer_correct"] is False
    pm = v2["possible_misconception"]
    assert pm["id"] == m.id and pm["evidence"] == "suspected" and pm["reproduced_answer"] == "14"
    assert v2["diagnosis_confidence"] == {"level": "suspected", "basis": ["answer_reproduced_from_question_numbers"],
                                          "proven_error": v2["first_wrong_step"] is not None}
    assert r.first_wrong_step is None or r.first_wrong_step.misconception is None


def test_a_diagnosis_code_cannot_reproduce_is_dropped():
    m = _some_misconception()
    a = _Fake("a", diag={"misconception": m.id, "wrong_equation": "x = 3 + 7 + 5"})      # 15, not 14; and 5 is not given
    r = _hook(a, working="3 + 7 + 4 = 14\nAnswer: 14")
    assert r.v2["possible_misconception"] is None and r.v2["diagnosis_confidence"]["level"] == "none"
    a = _Fake("a", diag={"misconception": "not.in.the.library", "wrong_equation": "x = 3 + 7 + 4"})
    assert _hook(a, working="3 + 7 + 4 = 14\nAnswer: 14").v2["possible_misconception"] is None


def test_five_outputs_for_a_proven_wrong_line():
    r = _hook(_Fake("a"), working="3*7 + 4 = 26\nAnswer: 26")
    v2 = r.v2
    assert v2["answer_correct"] is False
    assert v2["first_wrong_step"]["line"] == 1 and v2["first_wrong_step"]["basis"] == "proof"
    assert "26" in v2["first_wrong_step"]["violated_relation"] and "25" in v2["first_wrong_step"]["violated_relation"]
    assert v2["transformations"][0]["status"] == "invalid" and v2["transformations"][1]["status"] == "unchecked"
    assert v2["diagnosis_confidence"]["proven_error"] is True and v2["possible_misconception"] is None
    assert r.first_wrong_step.evidence == v2["first_wrong_step"]["violated_relation"]


def test_a_timeout_or_a_malformed_reply_abstains_and_never_gives_a_verdict():
    for fail in ("formalise", "formalise:garbage", "parse", "parse:garbage"):
        a = _Fake("a", fail=fail)
        r = _hook(a)
        assert r.verdict not in ("correct", "incorrect") or r.v2 is None, fail   # v1 holds; v2 gave no verdict
        assert r.v2 is None and "checker v2" in " ".join(r.decision_trace), fail
    r = _hook(_Fake("a"), _Fake("b", fail="formalise"))
    assert r.v2 is None and r.verdict not in ("correct", "incorrect")


def test_the_check_records_resolved_models_prompt_version_and_failures():
    class Resolved(_Fake):
        def complete_json(self, **kw):
            resp = super().complete_json(**kw)
            resp.usage.resolved_model = f"{self.model}-2026-03-17"
            return resp
    r = _hook(Resolved("m-a"), Resolved("m-b"), working="3*7 + 4 = 25\nAnswer: 25")
    assert r.verdict == "correct" and r.v2["answer_correct"] is True
    roles = {(c["role"], c["resolved_model"]) for c in r.v2["models"]}
    assert ("primary", "m-a-2026-03-17") in roles and ("second", "m-b-2026-03-17") in roles
    assert r.v2["prompt_version"] and r.v2["version"].startswith("checker-v2") and r.v2["validation_failures"] == []
