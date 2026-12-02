"""Backlog section 9: the checker golden set (src/prepzy_check/golden.py, scripts/golden_check.py)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from prepzy_check import golden
from prepzy_check.cartridge import load_all
from prepzy_check.catalog import LIVE

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def verified():
    return load_all(ROOT / "cartridges")          # the served (verified) bank only, as in production


def test_the_golden_set_is_versioned_big_enough_and_covers_every_open_exam():
    cases = golden.load()
    assert len(cases) >= 30
    by_exam = Counter(c.cartridge for c in cases)
    assert set(by_exam) >= set(LIVE) and all(by_exam[c] >= 10 for c in LIVE)
    kinds = Counter(c.kind for c in cases)
    assert kinds["right"] >= 10 and kinds["wrong"] >= 10
    assert len({c.id for c in cases}) == len(cases)
    head = golden.GOLDEN_PATH.read_text(encoding="utf-8").splitlines()[0]
    assert '"set_version"' in head


def test_zero_wrong_verdicts_and_zero_false_alarms_on_the_golden_set(verified):
    summary = golden.run(verified, golden.load())
    assert summary.wrong_verdicts == 0, summary.text()
    assert summary.false_alarms == 0, summary.text()
    assert summary.ok, summary.text()


def test_the_generated_part_matches_the_bank(verified):
    """A bank change that alters a generated case shows up here: rebuild with `golden_check.py build` and review."""
    on_file = [c for c in golden.load() if c.source != "reported"]
    fresh = golden.generate(verified, today="x")
    strip = lambda cs: [(c.id, c.lines, c.expect, c.first_wrong_line, c.key) for c in cs]  # noqa: E731
    assert strip(on_file) == strip(fresh)


def test_the_runner_catches_a_wrong_verdict_and_a_stale_key(verified):
    case = golden.load()[0]
    flipped = golden.GoldenCase(**{**case.__dict__, "id": "flip", "expect": "incorrect", "kind": "wrong",
                                   "first_wrong_line": 1})
    stale = golden.GoldenCase(**{**case.__dict__, "id": "stale", "key": {"choice": "Z"}})
    s = golden.run(verified, [flipped, stale])
    assert [o.status for o in s.outcomes] == ["wrong_verdict", "stale"] and not s.ok


def test_a_confirmed_verdict_report_is_appended_and_kept_by_build(verified, tmp_path):
    path = tmp_path / "g.jsonl"
    golden.build(verified, path, today="2026-12-01")
    case = golden.add_reported(verified, cartridge="sat_math", question_id="sat-alg-001",
                               lines=["3x + 5 = 20", "", "x = 5"], expect="correct", first_wrong_line=None,
                               note="verdict report, confirmed", path=path, today="2026-12-01")
    assert case.id == "sat-alg-001:reported1" and case.lines == ["3x + 5 = 20", "x = 5"]
    golden.build(verified, path)
    kept = [c for c in golden.load(path) if c.source == "reported"]
    assert [c.id for c in kept] == ["sat-alg-001:reported1"]
    assert golden.run(verified, kept).ok
    with pytest.raises(ValueError):
        golden.add_reported(verified, cartridge="sat_math", question_id="no-such-item", lines=["x = 1"],
                            expect="correct", first_wrong_line=None, note="", path=path)


def test_the_script_exits_zero_on_the_committed_set():
    import importlib.util
    spec = importlib.util.spec_from_file_location("golden_check", ROOT / "scripts" / "golden_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.main([]) == 0
