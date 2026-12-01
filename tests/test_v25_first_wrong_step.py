"""Pins the first-wrong-step benchmark definitions (docs/70, docs/59 section 4k). Synthetic corpus: a regression measure."""
import hashlib
from pathlib import Path

from prepzy_check import first_wrong_step as fws

ROOT = Path(__file__).resolve().parents[1]


def test_supported_definition_is_frozen_and_documented():
    digest = hashlib.sha256(fws.DEFINITION_TEXT.encode()).hexdigest()
    doc = (ROOT / "eval" / "checker" / "SUPPORTED_DEFINITION.md").read_text(encoding="utf-8")
    assert fws.DEFINITION_VERSION in doc and digest in doc, "definition changed: new version, new hash, say so in the report"
    assert fws.DEFINITION_TEXT.strip() in doc


def test_formal_line_examples():
    formal = ["Then divide by the number of values: 30/4 = 7.5", "= 30/4", "h1 + h2 = 5 + 6 = 11", "180° - 136° = 44°",
              "s = $80 - 25% × s", "x ≈ 3.14"]
    prose = ["Favorable outcomes = 5", "Range = largest number - smallest number", "Answer: 7.5",
             "Because k must divide 84, no possible k is greater than 84"]
    assert all(fws.is_formal_line(x) for x in formal)
    assert not any(fws.is_formal_line(x) for x in prose)


def _row(lines, verdict="incorrect", fwl=2, verified=True):
    return {"lines": lines, "label": {"verdict": verdict, "first_wrong_line": fwl},
            "provenance": {"verified_by_code": verified, "verifier_agreed": verified}}


def test_supported_readable_rules():
    ok = ["2 + 3 = 5", "5 * 2 = 11", "Answer: 11"]
    assert fws.supported_readable(_row(ok))
    assert not fws.supported_readable(_row(ok, verified=False))                  # S1
    assert not fws.supported_readable(_row(["2 + 3 = 5", "5 * 2 = 11"]))        # S2: no answer line
    assert not fws.supported_readable(_row(["Favorable outcomes = 5", "5 * 2 = 11", "Answer: 11"]))   # S3
    assert not fws.supported_readable(_row(["2 + 3 = 5", "so we multiply", "5 * 2 = 11", "Answer: 11"], fwl=3))
    assert fws.supported_readable(_row(["2 + 3 = 5", "5 * 2 = 10", "Answer: 10"], verdict="correct", fwl=None))


# ---------------------------------------------------------------- the metric dictionary on a hand-built fixture
def _item(label_verdict, fwl, res_verdict, res_line, *, mis=None, res_mis=None, supported=True, skill="s", exam="sat_math"):
    return {"corpus": {"exam": exam, "skill": skill, "input_type": "typed", "lines": ["1 + 1 = 2", "Answer: 2"], "provenance": {},
                       "label": {"verdict": label_verdict, "first_wrong_line": fwl, "misconception": mis, "error_kind": "arithmetic slip"}},
            "res": {"verdict": res_verdict, "first_wrong_line": res_line, "misconception": res_mis}, "supported": supported}


def test_metric_dictionary_numerators_and_denominators():
    items = [
        _item("incorrect", 2, "incorrect", 2, mis="m1", res_mis="m1"),                  # found, misconception right
        _item("incorrect", 1, "incorrect", 3, mis="m1", res_mis="m2"),                  # WRONG line, misconception wrong
        _item("incorrect", 1, "incorrect", None),                                        # incorrect verdict, no line
        _item("incorrect", 1, "abstain", None, supported=False),                         # abstained: a miss in view (a)
        _item("incorrect", 1, "needs_review", 1, supported=False),                       # a held line is NOT a found line
        _item("incorrect", 1, "correct", None),                                          # wrong verdict
        _item("correct", None, "correct", None),
        _item("correct", None, "incorrect", 2),                                          # false alarm, also a predicted line
    ]
    m = fws.metrics(items)
    assert (m["first_line_recall"]["k"], m["first_line_recall"]["n"]) == (1, 6)
    assert (m["first_line_precision"]["k"], m["first_line_precision"]["n"]) == (1, 3)    # lines named: items 1, 2 and the false alarm
    assert (m["misconception_accuracy"]["k"], m["misconception_accuracy"]["n"]) == (1, 2)
    assert (m["abstention_rate"]["k"], m["abstention_rate"]["n"]) == (2, 8)
    assert (m["verdict_accuracy_end_to_end"]["k"], m["verdict_accuracy_end_to_end"]["n"]) == (4, 8)   # three incorrect verdicts + a right "correct"
    assert (m["verdict_accuracy_of_judged"]["k"], m["verdict_accuracy_of_judged"]["n"]) == (4, 6)
    assert (m["wrong_verdicts"]["k"], m["wrong_verdicts"]["n"]) == (1, 4)
    assert (m["false_alarms"]["k"], m["false_alarms"]["n"]) == (1, 2)
    assert (m["wrong_line_identified"]["k"], m["wrong_line_identified"]["n"]) == (2, 3)
    v = fws.two_views(items)
    assert v["supported"]["first_line_recall"]["n"] == 4 and v["supported_share_of_wrong"]["n"] == 6   # view (b) never replaces (a)
    assert (v["supported_share_of_wrong"]["k"]) == 4
    lo, hi = fws.cp_bounds(0, 300)
    assert lo == 0.0 and 0.0121 < hi < 0.0123                                         # two-sided exact upper bound for 0 of 300


def test_taxonomy_outcomes_keep_wrong_line_separate():
    base = [_item("incorrect", 2, "incorrect", 2), _item("incorrect", 2, "incorrect", 1), _item("incorrect", 2, "incorrect", None),
            _item("incorrect", 2, "abstain", None), _item("incorrect", 2, "correct", None)]
    assert [fws.l3_outcome(i) for i in base] == ["correct line identified", "wrong line identified", "no line identified",
                                                 "abstained", "incorrect verdict (said the working is right)"]
    t = fws.taxonomy(base)
    assert t["l3"]["wrong line identified"] == 1 and t["l3"]["no line identified"] == 1 and t["wrong"] == 5
    assert fws.l2_math(base[0]) == "arithmetic"


# ---------------------------------------------------------------- the committed rows recompute to the documented figures
def test_committed_v2_rows_recompute_to_the_documented_headline():
    corpus = [r for p in sorted((ROOT / "eval" / "checker" / "corpus").glob("*.jsonl")) for r in fws.load_jsonl(p)]
    items = fws.join(corpus, fws.load_jsonl(ROOT / "reports" / "checker_eval" / "v2_15_rows.jsonl"))
    typed = [i for i in items if i["corpus"]["input_type"] == "typed"]
    m = fws.metrics(typed)
    assert (m["first_line_recall"]["k"], m["first_line_recall"]["n"]) == (828, 3166)        # docs/70 and docs/59 4j
    assert m["wrong_verdicts"]["k"] == 0 and m["false_alarms"]["k"] == 0
    assert m["abstention_rate"]["k"] == 525 and m["abstention_rate"]["n"] == 4938
    share = fws.two_views(typed)["supported_share_of_wrong"]
    assert share["n"] == 3166 and 0.5 < share["value"] < 0.9


def test_committed_v1_rows_and_report_are_current():
    corpus = [r for p in sorted((ROOT / "eval" / "checker" / "corpus").glob("*.jsonl")) for r in fws.load_jsonl(p)]
    for name, found, predicted, abstained in (("v1_code_rows.jsonl", 75, 97, 4676), ("v1_model_rows.jsonl", 244, 465, 3964)):
        typed = [i for i in fws.join(corpus, fws.load_jsonl(ROOT / "reports" / "checker_eval" / name)) if i["corpus"]["input_type"] == "typed"]
        m = fws.metrics(typed)
        assert (m["first_line_recall"]["k"], m["first_line_recall"]["n"]) == (found, 3166)
        assert m["first_line_precision"]["n"] == predicted and m["abstention_rate"]["k"] == abstained
    import importlib.util
    spec = importlib.util.spec_from_file_location("fws_baseline", ROOT / "scripts" / "first_wrong_step_baseline.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main(["--check"]) == 0, "reports/checker_eval/first_wrong_step_baseline.md is stale: rerun scripts/first_wrong_step_baseline.py"
