"""Round 5 Part 3: the abstention report runs on fixture data, respects consent, age, withdrawal and erasure, hides
small cells, leaks no ids or text, and is read-only."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from prepzy_check import abstention_report as A
from prepzy_check import erasure
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "abstention_sessions.json"


@pytest.fixture()
def store():
    s = Store(":memory:")
    A.load_fixture(s, json.loads(FIXTURE.read_text(encoding="utf-8")))
    return s


def _cell(rep, exam, source):
    return next(c for c in rep["cells"] if c["exam"] == exam and c["source"] == source)


def test_shares_by_exam_and_bank(store):
    rep = A.build_report(store, min_cell=5)
    bank = _cell(rep, "GRE", "bank")
    assert (bank["students"], bank["judged_lines"], bank["not_judged_lines"]) == (6, 18, 12)
    assert (bank["proved_right"], bank["proved_wrong"], bank["abstained"]) == (12, 6, 0)
    assert bank["share_proved_right"] == pytest.approx(0.6667, abs=1e-4)
    off = _cell(rep, "GRE", "off_bank")
    assert (off["proved_right"], off["proved_wrong"], off["abstained"]) == (6, 0, 12)
    assert off["share_abstained"] == pytest.approx(0.6667, abs=1e-4)
    for c in rep["cells"]:
        if not c["suppressed"]:
            assert c["share_proved_right"] + c["share_proved_wrong"] + c["share_abstained"] == pytest.approx(1, abs=2e-4)


def test_small_cells_are_suppressed(store):
    sat = _cell(A.build_report(store, min_cell=5), "SAT", "bank")
    assert sat["suppressed"] and sat["proved_wrong"] is None and sat["share_abstained"] is None
    shown = _cell(A.build_report(store, min_cell=1), "SAT", "bank")
    assert not shown["suppressed"] and shown["proved_wrong"] == 2


def test_only_adult_research_consenters_typed_and_finished(store):
    assert A.consented_students(store) == {f"s{i}" for i in range(1, 7)}
    rep = A.build_report(store, min_cell=1)
    # minor (even with guardian approval), withdrawn, never asked, unknown age, no account, photo and failed rows excluded
    assert _cell(rep, "GRE", "bank")["checks"] == 6
    assert _cell(rep, "GRE", "bank")["proved_wrong"] == 6
    assert rep["consented_students"] == 6


def test_erased_student_disappears(store):
    erasure.erase_student(store, None, "s1", b"k" * 32)
    rep = A.build_report(store, min_cell=1)
    assert "s1" not in A.consented_students(store)
    assert _cell(rep, "GRE", "bank")["students"] == 5


def test_guardian_approval_alone_never_includes_a_minor():
    s = Store(":memory:")
    A.load_fixture(s, {"accounts": [{"id": "m", "birth_year": 2010, "guardian_consent_at": "2026-11-01 00:00:00"}],
                       "research": [{"student": "m", "accepted": 1, "at": "2026-11-02 00:00:00"}],
                       "checks": [{"student": "m", "result": {"question": {"question_id": "q", "exam": "GRE"},
                                                              "lines": [{"index": 0, "text": "t", "status": "wrong"}]}}]})
    assert A.build_report(s, min_cell=1)["cells"] == []


def test_output_has_no_ids_or_text(store):
    out = json.dumps(A.build_report(store, min_cell=1)) + A.format_table(A.build_report(store, min_cell=1))
    for needle in ("s1", "minor@", "line 0", "qs1", "@example"):
        assert needle not in out.replace("students", "")


def test_unknown_status_is_abstained_not_proof():
    assert A.classify_line("something_new") == A.ABSTAINED
    assert A.classify_line(None) == A.ABSTAINED
    assert A.classify_line("off_track") == A.ABSTAINED


def test_report_is_read_only_and_does_not_touch_the_checker(store):
    before = [dict(r) for r in store.all("SELECT * FROM check_attempts")], [dict(r) for r in store.all("SELECT * FROM accounts")]
    A.build_report(store)
    assert ([dict(r) for r in store.all("SELECT * FROM check_attempts")], [dict(r) for r in store.all("SELECT * FROM accounts")]) == before
    src = (ROOT / "src" / "prepzy_check" / "abstention_report.py").read_text(encoding="utf-8")
    assert "prepzy_check.checker" not in src and "checker_v2" not in src and "import checker" not in src


def test_script_runs_on_the_fixture():
    for extra in ([], ["--json"]):
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "abstention_report.py"), "--fixture", str(FIXTURE),
                            "--min-cell", "1", *extra], capture_output=True, text=True, cwd=ROOT,
                           env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"})
        assert p.returncode == 0, p.stderr
        assert "GRE" in p.stdout
