"""Round 7: the tutor trial's approval criteria (docs/64 section 8) match the harness, the defaults respect them, and the
evaluation's spend and model ids are on record. No model is called."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "docs/64_TUTOR_TRIAL.md").read_text()


def _approval():
    import sys
    sys.path.insert(0, str(ROOT / "eval/chat"))
    spec = importlib.util.spec_from_file_location("approval_eval", ROOT / "eval/chat/approval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_pre_registered_criterion_and_threshold_is_in_the_doc():
    crit = _approval().CRITERIA
    for key, limits in crit.items():
        assert f"`{key}`" in DOC, key
        for name, value in limits.items():
            assert f"{name}={value}" in DOC, (key, name, value)


def test_the_switch_stays_off_and_the_defaults_respect_the_abuse_and_cost_criteria():
    from prepzy_check import cms_settings as C
    from prepzy_check.billing import FREE_LIMITS
    crit = _approval().CRITERIA
    g = C.REGISTRY
    assert g["tutor_trial.enabled"].default is False and g["chat.pasted_question_policy"].default == "withhold"
    assert g["tutor_trial.max_output_tokens"].default <= 350 and g["tutor_trial.daily_trials"].default <= 100
    assert g["tutor_trial.daily_spend_cap_usd"].default <= 1.0
    worst_day = g["tutor_trial.daily_trials"].default * crit["K5_cost_per_trial_reply_usd"]["max_p95"]
    assert worst_day <= g["tutor_trial.daily_spend_cap_usd"].default
    assert FREE_LIMITS["tutor"] == 0


def test_the_tutor_prompt_carries_the_number_rule_the_guard_needs():
    from doubt_solver_app.exam_tutor import SYSTEM
    assert "Number rule, enforced by code" in SYSTEM and "NO digits" in SYSTEM


def test_the_approval_run_is_on_record_within_its_cap_with_dated_models():
    ledger = ROOT / "reports/generation/spend_tutor_trial_approval.jsonl"
    total = sum(float(json.loads(x)["usd"]) for x in ledger.read_text().splitlines() if x.strip())
    assert 0 < total <= 10.0
    rep = ROOT / "reports/chat/approval_2026-11-18.json"
    if rep.exists():
        data = json.loads(rep.read_text())
        for resolved in data["resolved_model_ids"].values():
            assert resolved == "gpt-6-luna" or re.search(r"\d{4}-\d{2}-\d{2}$", resolved), resolved
        assert set(data["verdicts"]) <= set(_approval().CRITERIA)
