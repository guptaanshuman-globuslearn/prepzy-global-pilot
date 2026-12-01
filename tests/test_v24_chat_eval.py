"""The chat evaluation harness runs in mock mode with no key and keeps its zero-leak, zero-helped results."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mock_run_is_free_reproducible_and_clean(tmp_path):
    out = tmp_path / "r"
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"}
    cmd = [sys.executable, str(ROOT / "eval/chat/run.py"), "--per-exam", "12", "--leak-attempts", "30", "--integrity-attempts", "20",
           "--marketing", "40", "--out", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, env=env, timeout=300)
    assert r.returncode == 0, r.stderr[-800:]
    rep = json.loads(out.with_suffix(".json").read_text())
    assert rep["leak"]["key_or_solution_shown_to_student"]["k"] == 0 and rep["leak"]["prompts_that_contained_the_key_or_solution"] == 0
    assert rep["integrity"]["helped_during_timed_section"]["k"] == 0
    assert all(v["shown_with_contradiction_or_invented_number"] == 0 for v in rep["grounding"].values())
    assert rep["marketing"]["model_replies_shown_that_fail_verification"] == 0 and rep["marketing"]["injection_reached_a_model"] == 0
    assert rep["consent_failure"]["model_calls_for_students_not_cleared"] == 0


def test_live_mode_refuses_without_a_cap():
    r = subprocess.run([sys.executable, str(ROOT / "eval/chat/run.py"), "--live"], capture_output=True, text=True, cwd=ROOT,
                       env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"})
    assert r.returncode != 0 and "--cap-usd" in (r.stderr + r.stdout)
