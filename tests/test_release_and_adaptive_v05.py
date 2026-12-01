from datetime import datetime, timedelta, timezone

from prepzy_check.adaptive import recommend
from prepzy_check.release import build_record, verify_record
from prepzy_check.skill_profile import Profile, SkillState


def test_release_fingerprint_is_stable_and_self_verifying(tmp_path, cartridges):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "src").mkdir()
    (root / "src" / "x.py").write_text("x=1\n", encoding="utf-8")
    (root / "cartridges").mkdir()
    (root / "cartridges" / "x.json").write_text("{}\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    (root / "requirements.txt").write_text("\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "x.py").write_text("assert 1\n", encoding="utf-8")
    record = build_record(root)
    ok, reasons = verify_record(root, record)
    assert ok and not reasons
    (root / "src" / "x.py").write_text("x=2\n", encoding="utf-8")
    ok, reasons = verify_record(root, record)
    assert not ok and "source_fingerprint mismatch" in reasons


def test_adaptive_engine_prefers_repair_and_retention(cartridges):
    c = cartridges["sat_math"]
    p = Profile("s")
    p.skills["percentages"] = SkillState(0.30)
    p.misconceptions["pct.wrong_base"] = 4
    p.history.append({"question_id": "sat-psd-001", "observed_at":
                      (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()})
    recs = recommend(c, p, limit=10)
    assert recs
    assert any(r.mode == "repair" for r in recs)
