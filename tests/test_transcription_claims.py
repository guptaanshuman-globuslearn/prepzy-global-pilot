"""Transcription V2 and Mathpix stay off and unadvertised, and the docs say what is and is not proven (docs/65)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_flag_is_off_by_default_at_stage_zero_and_never_advertised():
    from prepzy_check import flags, upgrade
    f = flags.DEFAULTS["transcription_v2"]
    assert f["on"] is False and f["percent"] == 0 and f["paused"] is False
    assert "transcription_v2" in upgrade.NEVER_ADVERTISED
    from prepzy_check import site_content
    assert "transcription_v2" in site_content.ALWAYS_LIMITED


def test_the_routes_do_not_exist_unless_the_deployment_switch_is_set(monkeypatch):
    from prepzy_check.transcribe import routes
    monkeypatch.delenv("PREPZY_TRANSCRIPTION_V2", raising=False)
    assert routes.enabled({}) is False and routes.enabled({"PREPZY_TRANSCRIPTION_V2": "0"}) is False
    assert "PREPZY_TRANSCRIPTION_V2" not in (ROOT / "docker-compose.yml").read_text()


def test_public_pages_name_no_reading_vendor_and_claim_no_handwriting_accuracy():
    for page in ("index.html", "facts.html", "trust.html", "how-we-verify.html", "pricing.html"):
        f = ROOT / "web" / page
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8").lower()
        assert "mathpix" not in text, page
        assert not re.search(r"(handwriting|photo)[^.<]{0,80}\b\d{2,3}(\.\d)?\s?%", text), page


def test_the_pilot_doc_states_the_flag_is_off_and_the_real_data_criteria_are_unmet():
    doc = (ROOT / "docs/65_TRANSCRIPTION_PILOT.md").read_text(encoding="utf-8")
    assert "stays **off**" in doc and "unadvertised" in doc
    sec = doc[doc.index("## 11. Approval criteria"):]
    for row in ("R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"):
        assert re.search(rf"\| {row} \|", sec), row
    run = (ROOT / "docs/65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md").read_text(encoding="utf-8")
    assert "NOT ready to run" in run and "never set the environment variable first" in run


def test_the_rollout_runbook_matches_the_code_it_describes():
    from prepzy_check import flags
    run = (ROOT / "docs/65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md").read_text(encoding="utf-8")
    assert flags.STAGES["transcription_v2"] == (0, 5, 25, 100)
    assert str(flags.DEFAULTS["transcription_v2"]["pause_threshold"]) in run
    assert str(flags.DEFAULTS["transcription_v2"]["min_lines"]) in run
    assert "disagreement_counts" in run and hasattr(flags, "disagreement_counts")
    assert "transcription-v2-auto-pause" in (ROOT / "scripts/daily_jobs.py").read_text()


def test_the_second_evaluation_numbers_in_the_doc_come_from_the_committed_report():
    import json
    rep = json.loads((ROOT / "reports/transcription_pilot/eval2_pooled.json").read_text())
    doc = (ROOT / "docs/65_TRANSCRIPTION_PILOT.md").read_text(encoding="utf-8")
    for cond in ("clean", "stress"):
        v = rep["conditions"][cond]["verdicts"]["mini_faithful2+mathpix@page_quality_ignored"]
        assert v["S1_silent_accepted_k"] == 0 and v["S1_n_error_lines"] == 574 and v["S1_pass"] is True
    s = rep["conditions"]["stress"]["designs"]["mini_faithful2+mathpix@page_quality_ignored"]["no_default"]
    k = s["error_lines_corrected_reading_offered_not_default"]
    assert f"{k['k']}/{k['n']}" == "21/574" and "21/574 = 3.7%" in doc
    c = rep["conditions"]["clean"]["designs"]["mini_faithful2+mathpix@as_shipped"]
    assert "1,282/1,476" in doc and c["line_exact_match"]["k"] == 1282
    assert "**The approval criteria are NOT met.**" in doc
