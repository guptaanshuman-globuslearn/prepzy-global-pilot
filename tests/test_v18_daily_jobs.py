"""scripts/daily_jobs.py: scheduling decisions as pure functions (no sleeping, no subprocesses)."""

import importlib.util
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("daily_jobs", ROOT / "scripts" / "daily_jobs.py")
dj = importlib.util.module_from_spec(_spec)
sys.modules["daily_jobs"] = dj                    # dataclasses look the module up while building
_spec.loader.exec_module(dj)

HOUR, MAX, RETRY = 2, 3, 60


def at(day: int, h: int, m: int = 0) -> datetime:
    return datetime(2026, 11, day, h, m, tzinfo=timezone.utc)


class Runner:
    def __init__(self, results=None):
        self.calls, self.results = [], list(results or [])

    def __call__(self, job):
        self.calls.append(job.name)
        return self.results.pop(0) if self.results else True


def _tick(states, now, runner, jobs=dj.JOBS[:1]):      # the scheduling logic, on the first job
    return dj.tick(jobs, states, now, HOUR, MAX, RETRY, runner=runner)


def test_not_due_before_the_hour_then_due_and_runs_once_per_day():
    states, r = {}, Runner()
    assert _tick(states, at(10, 1, 59), r) == []
    assert _tick(states, at(10, 2, 0), r) == ["weekly-learning-memory-email"]
    for later in (at(10, 2, 1), at(10, 9), at(10, 23, 59)):
        assert _tick(states, later, r) == []                        # safe: never twice a day
    assert _tick(states, at(11, 1), r) == []
    assert _tick(states, at(11, 2, 5), r) == ["weekly-learning-memory-email"]
    assert len(r.calls) == 2


def test_runner_started_after_the_hour_catches_up_immediately():
    r = Runner()
    assert _tick({}, at(10, 15), r) == ["weekly-learning-memory-email"]


def test_failure_is_retried_after_backoff_and_gives_up_after_max_attempts():
    states, r = {}, Runner([False, False, False])
    assert _tick(states, at(10, 2), r)
    assert _tick(states, at(10, 2, 30), r) == []                    # inside the back-off
    assert _tick(states, at(10, 3), r)                              # second attempt
    assert _tick(states, at(10, 4), r)                              # third attempt
    assert _tick(states, at(10, 6), r) == []                        # gave up for today
    assert len(r.calls) == 3
    assert _tick(states, at(11, 2), r)                              # a new day starts clean
    assert states["weekly-learning-memory-email"].done is True


def test_success_after_a_failure_stops_retries():
    states, r = {}, Runner([False, True])
    _tick(states, at(10, 2), r)
    _tick(states, at(10, 3), r)
    assert _tick(states, at(10, 5), r) == [] and len(r.calls) == 2


def test_a_failing_job_does_not_block_the_others():
    jobs = (dj.Job("a", ("-c", "pass")), dj.Job("b", ("-c", "pass")))
    states, r = {}, Runner([False, True])
    assert _tick(states, at(10, 2), r, jobs) == ["a", "b"]
    assert states["a"].done is False and states["b"].done is True


def test_is_due_and_record_are_pure():
    st = dj.JobState()
    assert dj.is_due(st, at(10, 3), HOUR, MAX) and st.day is None
    after = dj.record(dj.roll_over(st, at(10, 3)), at(10, 3), False, RETRY)
    assert after.attempts == 1 and after.retry_at == at(10, 4)
    assert dj.is_due(after, at(10, 3, 59), HOUR, MAX) is False
    assert dj.is_due(after, at(10, 4), HOUR, MAX) is True


def test_non_utc_clock_is_normalised():
    ist = timezone(timedelta(hours=5, minutes=30))
    # 07:00 IST is 01:30 UTC: not yet due; 07:30 IST is 02:00 UTC: due
    assert not dj.is_due(dj.JobState(), datetime(2026, 11, 10, 7, 0, tzinfo=ist), HOUR, MAX)
    assert dj.is_due(dj.JobState(), datetime(2026, 11, 10, 7, 30, tzinfo=ist), HOUR, MAX)


def test_next_wake_sleeps_until_due_but_never_longer_than_the_poll():
    name = "weekly-learning-memory-email"
    assert dj.next_wake({name: dj.JobState()}, at(10, 1, 59), HOUR, MAX, 60) == 60.0
    assert dj.next_wake({name: dj.JobState()}, datetime(2026, 11, 10, 1, 59, 50,
                                                         tzinfo=timezone.utc), HOUR, MAX, 60) == 10.0
    assert dj.next_wake({name: dj.JobState()}, at(10, 3), HOUR, MAX, 60) == 1.0   # due now
    done = dj.record(dj.JobState(), at(10, 2), True, RETRY)
    assert dj.next_wake({name: done}, at(10, 2), HOUR, MAX, 600) == 600.0
    failed = dj.record(dj.JobState(), at(10, 2), False, RETRY)
    assert dj.next_wake({name: failed}, at(10, 2, 59), HOUR, MAX, 600) == 60.0
    assert dj.next_wake({}, at(10, 2), HOUR, MAX, 30) == 30.0


def test_job_registry_runs_the_weekly_email_and_list_works(capsys):
    assert [j.argv for j in dj.JOBS] == [("-m", "prepzy_check.memory"),
                                         ("-m", "prepzy_check.flags", "--check-transcription"),   # round 3 (D8)
                                         ("-m", "prepzy_check.flags", "--check-checker-v2"),      # round 5 kill switch
                                         ("-m", "prepzy_check.review_reminders")]                 # release B4
    assert len({j.name for j in dj.JOBS}) == len(dj.JOBS)
    assert dj.main(["--list"]) == 0
    assert "prepzy_check.memory" in capsys.readouterr().out


def test_run_job_reports_exit_status_and_timeouts():
    assert dj.run_job(dj.Job("ok", ("-c", "pass"))) is True
    assert dj.run_job(dj.Job("bad", ("-c", "raise SystemExit(3)"))) is False
    assert dj.run_job(dj.Job("slow", ("-c", "import time; time.sleep(5)"), timeout_seconds=1)) is False


def test_compose_has_one_scheduler_on_the_app_image_after_migrations():
    d = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    s = d["services"]["scheduler"]
    assert s["build"] == d["services"]["app"]["build"]               # same image, no new dependency
    assert s["command"][:2] == ["python", "scripts/daily_jobs.py"]
    assert s["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert s["environment"]["PREPZY_AUTO_MIGRATE"] == "0"
    assert "ports" not in s and s.get("deploy", {}).get("replicas", 1) == 1
