"""The hand-checked calibration set (eval/checker/calibration): its file is consistent with the stored per-row results and
its error bounds are what docs/59 section 4j states. Pure file checks: no model call."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _rows():
    return [json.loads(x) for x in (ROOT / "eval/checker/calibration/calibration_v1.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]


def _upper(k: int, n: int) -> float:
    from scipy.stats import beta
    return float(beta.ppf(0.975, k + 1, n - k)) if k < n else 1.0


def test_the_set_is_90_distinct_judged_rows_matching_the_stored_results():
    rows = _rows()
    assert len(rows) == 90 and len({r["question"] for r in rows}) == 90
    stored = {json.loads(x)["id"]: json.loads(x) for x in (ROOT / "reports/checker_eval/v2_15_rows.jsonl").read_text(encoding="utf-8").splitlines()}
    corpus = {json.loads(x)["id"] for p in (ROOT / "eval/checker/corpus").glob("*.jsonl") for x in p.read_text(encoding="utf-8").splitlines()}
    for r in rows:
        assert r["id"] in corpus and stored[r["id"]]["verdict"] == r["checker_verdict"] in ("correct", "incorrect")
        assert stored[r["id"]]["first_wrong_line"] == r["checker_first_wrong_line"]


def test_no_wrong_verdict_no_false_alarm_no_wrong_line_and_the_bounds():
    rows = _rows()
    wrong_work = [r for r in rows if not r["hand_working_correct"]]
    right_work = [r for r in rows if r["hand_working_correct"]]
    assert len(wrong_work) == 60 and len(right_work) == 30
    assert sum(r["checker_verdict"] == "correct" for r in wrong_work) == 0          # wrong verdicts
    assert sum(r["checker_verdict"] == "incorrect" for r in right_work) == 0        # false alarms
    named = [r for r in rows if r["checker_first_wrong_line"]]
    assert len(named) == 30 and all(r["hand_agrees_named_line"] for r in named)
    assert round(_upper(0, 60), 3) == 0.060 and round(_upper(0, 30), 3) == 0.116 and round(_upper(0, 90), 3) == 0.040
