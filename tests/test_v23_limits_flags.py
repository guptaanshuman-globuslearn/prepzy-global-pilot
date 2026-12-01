"""Brief 8.2 / D8: Ask Prepzy's allowance is a CMS usage limit; feature flags with cohorts; the transcription V2
staged rollout and its automatic pause."""
from prepzy_check import assistant
from prepzy_check.db import Store
from prepzy_check.flags import FlagError, Flags, bucket, wilson_upper
from prepzy_check.limits import KINDS, UsageLimits

import pytest


def test_assistant_allowance_is_a_usage_limit_the_cms_can_change(monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "standard")
    db = Store(":memory:")
    assert "assistant" in KINDS
    assert assistant.daily_limit(db, "free") == 15 and assistant.daily_limit(db, "paid") == 150
    UsageLimits(db).update({"free": {"assistant": 40}}, "owner-1")
    assert assistant.daily_limit(db, "free") == 40


def test_cohort_rollout_is_stable_and_staged():
    db = Store(":memory:")
    f = Flags(db)
    assert not f.configured("transcription_v2") and f.allows("transcription_v2", "s1")   # deploy switch decides
    f.update({"transcription_v2": {"on": True, "percent": 5}}, "owner-1")
    five = {s for s in (f"s{i}" for i in range(2000)) if f.enabled("transcription_v2", s)}
    assert 50 < len(five) < 150                                                 # about 5%
    with pytest.raises(FlagError):
        f.update({"transcription_v2": {"percent": 100}}, "owner-1")              # one stage at a time
    with pytest.raises(FlagError):
        f.update({"transcription_v2": {"percent": 50}}, "owner-1")               # not an approved stage
    f.update({"transcription_v2": {"percent": 25}}, "owner-1")
    twenty_five = {s for s in (f"s{i}" for i in range(2000)) if f.enabled("transcription_v2", s)}
    assert five <= twenty_five                                                   # nobody loses the feature
    assert bucket("transcription_v2", "s1") == bucket("transcription_v2", "s1")


def test_transcription_pauses_itself_on_a_high_correction_rate():
    db = Store(":memory:")
    f = Flags(db)
    f.update({"transcription_v2": {"on": True, "percent": 5}}, "owner-1")
    assert f.check_transcription(100, 40)["paused"] is False                    # too little evidence yet
    assert f.check_transcription(1000, 100)["paused"] is False                  # upper bound about 0.12 < 0.15
    d = f.check_transcription(1000, 160)
    assert d["paused"] is True and d["upper95"] > 0.15
    assert not any(f.enabled("transcription_v2", f"s{i}") for i in range(500))
    assert 0.0 < wilson_upper(0, 50) < 0.1


def test_the_approved_role_table_is_enforced():
    from prepzy_check.cms_roles import Staff
    gen = Staff("g", "g@x", "Gen", "automation_generate", ("sat_math",))
    ver = Staff("v", "v@x", "Ver", "automation_verify", ("sat_math",))
    assert gen.can("content.draft", "sat_math") and not gen.can("content.review", "sat_math")
    assert ver.can("content.review", "sat_math") and not ver.can("content.draft", "sat_math")
    assert not gen.can("content.approve", "sat_math") and not ver.can("content.approve", "sat_math")
    lead = Staff("l", "l@x", "Lead", "content_lead", ("gre_quant",))
    assert lead.can("limits.manage") and lead.can("serving.pull", "gre_quant") and not lead.can("serving.pull", "sat_math")
    assert not lead.can("flags.manage") and not lead.can("staff.manage")
    mkt = Staff("m", "m@x", "Mkt", "marketing_editor", ("*",))
    assert mkt.can("marketing.edit") and not mkt.can("content.draft", "sat_math") and not mkt.can("limits.manage")
    an = Staff("a", "a@x", "An", "analyst", ("*",))
    assert an.can("analytics.read") and not any(an.can(p) for p in ("content.draft", "limits.manage", "support.lookup"))
    sup = Staff("s", "s@x", "Sup", "support", ("*",))
    assert sup.can("support.lookup") and not sup.can("content.draft", "sat_math")
    assert Staff("o", "o@x", "Own", "owner", ("*",)).can("flags.manage")


def test_the_daily_monitor_counts_corrected_lines_and_is_scheduled():
    import json as _json
    from pathlib import Path
    from prepzy_check.flags import transcription_counts
    db = Store(":memory:")
    with db.tx() as c:
        for n, lines in ((1, [{"key": "a", "latex": "x=1"}, {"key": "b", "latex": "y=2"}]),
                         (2, [{"key": "a", "latex": "x=1"}, {"key": "b", "latex": "y=3"}])):
            c.execute("INSERT INTO tx_versions(submission_id, student, version_no, method, actor, lines_json, "
                      "parser_version, status) VALUES ('s1','st',?, 'm','a',?, 'p','ok')", (n, _json.dumps(lines)))
    assert transcription_counts(db) == (2, 1)
    jobs = (Path(__file__).resolve().parents[1] / "scripts/daily_jobs.py").read_text()
    assert "--check-transcription" in jobs
