"""Checker v2 staged rollout and kill switch (docs/59 section 9). The flag stays off by default."""
import json

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse
from prepzy_check import checker_rollout as cr
from prepzy_check import flags as flagmod
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.flags import Flags, FlagError, bucket
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore

Q = "A club buys 3 boxes of 7 pens and 4 loose pens. How many pens does the club buy in total?"
WORK = "3*7 + 4 = 25\nAnswer: 25"


class Fake:
    name = "fake"

    def __init__(self, model):
        self.model, self.calls = model, 0

    def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
        self.calls += 1
        data = json.loads(prompt)
        if "lines" in data:
            return ModelResponse({"lines": [{"relations": [ln]} if not ln.lower().startswith("answer") else
                                            {"answer": ln[8:]} for ln in data["lines"]]})
        return ModelResponse({"variables": {}, "equations": [], "target": "3*7 + 4"})


@pytest.fixture(autouse=True)
def _fast_flag_cache(monkeypatch):
    monkeypatch.setattr(flagmod, "REFRESH_SECONDS", 0.0)


def _client(tmp_path):
    db = Store(":memory:")
    app = create_app(llm=ScriptedLLM({"steps": [], "concept_tags": []}), reader=TranscriptReader(), db=db,
                     serve_web=False, store=ProfileStore(tmp_path / "p", b"profile-secret-for-checker-v2-rollout"))
    client = TestClient(app)
    r = client.post("/v1/auth/signup", json={"email": "ro-adult@example.test", "password": "CorrectHorse9!",
                                              "birth_year": 1990})
    assert r.status_code == 200, r.text
    a, b = Fake("model-a"), Fake("model-b")
    app.state.checker.v2_models = (a, b, None)
    return client, db, {"Authorization": "Bearer " + r.json()["token"]}, (a, b)


def _check(client, headers, working=WORK):
    r = client.post("/v1/check", headers=headers, json={"cartridge": "sat_math", "question_text": Q,
                                                         "working": working})
    assert r.status_code == 200, r.text
    return r.json()


def _uses_v2(out):
    return "checker v2" in " ".join(out["decision_trace"])


def _stage(db, pct):
    Flags(db).update({"checker_v2": {"on": True, "percent": pct}}, "owner")


def _evidence_id(db):
    return db.one("SELECT id FROM offbank_evidence ORDER BY created DESC LIMIT 1")["id"]


def test_default_is_off_and_never_advertised():
    d = flagmod.DEFAULTS["checker_v2"]
    assert d["on"] is False and d["percent"] == 0 and d["paused"] is False
    assert flagmod.STAGES["checker_v2"] == (0, 5, 25, 100)
    from prepzy_check.upgrade import NEVER_ADVERTISED
    assert "checker_v2" in NEVER_ADVERTISED


def test_stages_are_one_at_a_time_and_the_cohort_only_grows():
    db = Store(":memory:")
    f = Flags(db)
    with pytest.raises(FlagError):
        f.update({"checker_v2": {"on": True, "percent": 25}}, "owner")          # 0 -> 25 skips 5
    with pytest.raises(FlagError):
        f.update({"checker_v2": {"on": True, "percent": 10}}, "owner")          # not an approved stage
    students = [f"student-{i}" for i in range(2000)]
    seen: list[set] = []
    for pct in (5, 25, 100):
        f.update({"checker_v2": {"on": True, "percent": pct}}, "owner")
        seen.append({s for s in students if f.enabled("checker_v2", s)})
    assert seen[0] <= seen[1] <= seen[2] and len(seen[2]) == len(students)
    assert 0.03 < len(seen[0]) / len(students) < 0.07 and 0.20 < len(seen[1]) / len(students) < 0.30
    assert bucket("checker_v2", "student-1") == bucket("checker_v2", "student-1")      # stable per student


def test_a_stage_that_is_off_or_zero_serves_nobody():
    db = Store(":memory:")
    f = Flags(db)
    assert not any(f.enabled("checker_v2", f"s{i}") for i in range(300))
    f.update({"checker_v2": {"on": True}}, "owner")                                   # on at 0% still serves nobody
    assert not any(f.enabled("checker_v2", f"s{i}") for i in range(300))


def test_rollback_restores_the_old_path_after_a_wrong_verdict(tmp_path):
    client, db, headers, (a, b) = _client(tmp_path)
    baseline = _check(client, headers)                                                # flag off: the v1 path
    assert not _uses_v2(baseline) and a.calls == 0
    for pct in (5, 25, 100):
        _stage(db, pct)
    judged = _check(client, headers, WORK + "\n")                                     # a fresh attempt on v2
    assert _uses_v2(judged) and a.calls > 0
    ev = _evidence_id(db)
    out = cr.record_outcome(db, Flags(db), ev, "wrong_verdict", "reviewer-1", note="hand-checked: working was right")
    assert out["kill_switch"]["action"] == "rolled_back"
    f = Flags(db).get("checker_v2")
    assert f["paused"] is True and f["rolled_back_from"] == 100 and "wrong verdict" in f["paused_reason"]
    calls_before = a.calls + b.calls
    after = _check(client, headers, "3*7 + 4 = 25\nAnswer:   25")                     # the old path again
    assert not _uses_v2(after) and a.calls + b.calls == calls_before                  # no v2 model was called
    assert after["verdict"] == baseline["verdict"] and after["decision_trace"] == baseline["decision_trace"]


def test_a_false_alarm_also_halts_and_a_confirmed_review_does_not(tmp_path):
    client, db, headers, _ = _client(tmp_path)
    for pct in (5, 25, 100):
        _stage(db, pct)
    assert _uses_v2(_check(client, headers))
    ev = _evidence_id(db)
    ok = cr.record_outcome(db, Flags(db), ev, "confirmed", "reviewer-1")
    assert ok["kill_switch"] is None and Flags(db).get("checker_v2")["paused"] is False
    assert _uses_v2(_check(client, headers, "3*7 + 4 = 25\nAnswer:  25"))
    cr.record_outcome(db, Flags(db), ev, "false_alarm", "reviewer-2")
    assert Flags(db).get("checker_v2")["paused"] is True
    assert not _uses_v2(_check(client, headers, "3*7 + 4 = 25\nAnswer:   25"))


def test_nothing_unresolved_blocks_a_stage_raise_a_resume_or_a_restart(tmp_path):
    client, db, headers, _ = _client(tmp_path)
    for pct in (5, 25, 100):
        _stage(db, pct)
    assert _uses_v2(_check(client, headers))
    f = Flags(db)
    r = cr.record_outcome(db, f, _evidence_id(db), "wrong_verdict", "rev")
    with pytest.raises(FlagError):
        f.update({"checker_v2": {"percent": 100, "paused": False}}, "owner")          # resume while open
    f.update({"checker_v2": {"percent": 25}}, "owner")                                # stepping DOWN is always allowed
    with pytest.raises(FlagError):
        f.update({"checker_v2": {"percent": 100}}, "owner")                           # raising while open
    with pytest.raises(cr.RolloutError):
        cr.resolve(db, r["audit_id"], "rev", "")                                      # a note is required
    cr.resolve(db, r["audit_id"], "rev", "cause: parse mapped the wrong letter; fixed in code and tested")
    f.update({"checker_v2": {"paused": False}}, "owner")                              # now it may resume
    assert not Flags(db).get("checker_v2")["paused"]
    assert not cr.status(db, f)["unresolved"]["wrong_verdict"]


def test_kill_switch_is_idempotent_and_leaves_a_flag_that_is_off_alone():
    db = Store(":memory:")
    f = Flags(db)
    with db.tx() as c:
        c.execute("INSERT INTO checker_v2_audit(id, evidence_id, outcome, source, reviewer) "
                  "VALUES ('x1','e1','false_alarm','staff','r')")
    assert f.check_checker_v2().get("action") is None and not f.get("checker_v2")["paused"]    # off: untouched
    _bad = f.checker_v2_open_errors()
    assert _bad == {"wrong_verdict": 0, "false_alarm": 1}
    with pytest.raises(FlagError):
        f.update({"checker_v2": {"on": True}}, "owner")                               # cannot even start


def test_daily_monitor_pauses_a_running_stage(tmp_path):
    db = Store(":memory:")
    f = Flags(db)
    for pct in (5, 25):
        f.update({"checker_v2": {"on": True, "percent": pct}}, "owner")
    with db.tx() as c:                                                                # a row added outside record_outcome
        c.execute("INSERT INTO checker_v2_audit(id, evidence_id, outcome, source, reviewer) "
                  "VALUES ('x1','e1','wrong_verdict','student_report','r')")
    assert f.check_checker_v2()["action"] == "rolled_back"
    assert f.check_checker_v2().get("action") is None                                 # second run: already paused
    assert not any(f.enabled("checker_v2", f"s{i}") for i in range(200))


def test_only_checker_v2_records_can_be_reviewed(tmp_path):
    client, db, headers, _ = _client(tmp_path)
    with pytest.raises(cr.RolloutError):
        cr.record_outcome(db, Flags(db), "nope", "wrong_verdict", "rev")
    with pytest.raises(cr.RolloutError):
        cr.record_outcome(db, Flags(db), "nope", "wrong_verdict", " ")
