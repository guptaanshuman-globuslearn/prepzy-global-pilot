"""Scheduled jobs run once per day across scheduler copies (jobs.py, scripts/daily_jobs.py), and the
weekly email is sent once per student per week even when two runners race (memory.py)."""

import importlib.util
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

from prepzy_check import jobs
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("daily_jobs", ROOT / "scripts" / "daily_jobs.py")
dj = importlib.util.module_from_spec(spec)
sys.modules["daily_jobs"] = dj
spec.loader.exec_module(dj)

NOW = datetime(2026, 11, 10, 3, 0, tzinfo=timezone.utc)


def two_stores(tmp_path):
    path = str(tmp_path / "jobs.db")
    return Store(path), Store(path)


def test_claim_is_exclusive_done_is_final_failed_and_stale_are_retried(tmp_path):
    a, b = two_stores(tmp_path)
    assert jobs.claim(a, "j", "2026-11-10", "A", now=100.0)
    assert not jobs.claim(b, "j", "2026-11-10", "B", now=101.0)          # running, lease alive
    jobs.finish(a, "j", "2026-11-10", "A", ok=False)
    assert jobs.claim(b, "j", "2026-11-10", "B", now=102.0)              # failed: retried
    jobs.finish(b, "j", "2026-11-10", "B", ok=True)
    assert not jobs.claim(a, "j", "2026-11-10", "A", now=1e12)           # done is final
    assert jobs.claim(a, "j", "2026-11-11", "A", now=103.0)              # a new day
    assert jobs.claim(b, "j", "2026-11-11", "B", now=1e6)                 # stale lease taken over
    assert not jobs.claim(a, "j", "2026-11-11", "A", max_attempts=2, now=1e12)  # attempts exhausted


def test_two_scheduler_copies_run_each_job_once(tmp_path):
    a, b = two_stores(tmp_path)
    runs = []
    lock = threading.Lock()

    def runner(job):
        with lock:
            runs.append(job.name)
        return True
    gate = threading.Barrier(2)

    def copy(store, owner):
        gate.wait()
        dj.tick(dj.JOBS, {}, NOW, 2, 3, 60, runner=runner, claims=(store, owner))
    t = [threading.Thread(target=copy, args=(a, "A")), threading.Thread(target=copy, args=(b, "B"))]
    [x.start() for x in t]
    [x.join() for x in t]
    assert sorted(runs) == sorted(j.name for j in dj.JOBS)
    # a restarted copy (fresh in-memory state) does not run it again that day
    assert dj.tick(dj.JOBS, {}, NOW, 2, 3, 60, runner=runner, claims=(a, "A2")) == []


def test_weekly_email_is_sent_once_when_two_runners_race(tmp_path, monkeypatch):
    from prepzy_check.memory import Memory
    a, b = two_stores(tmp_path)
    sent = []
    gate = threading.Barrier(2)

    class Mailer:
        def send(self, to, subject, body, kind=None):
            sent.append(to)
            return True

    class Notes:
        def prefs(self, s):
            return {"snooze_until": None, "progress": True}
    mems = []
    for st in (a, b):
        m = Memory.__new__(Memory)
        m.db, m._secret = st, b"k" * 16
        m.weekly_report = lambda s, now: {"has_news": True, "from": "a", "to": "b"}
        m.email_body = lambda *args: "body"
        mems.append(m)
    with a.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash, email_verified_at) VALUES ('s1','s1@x.co','h',"
                  "datetime('now'))")
        c.execute("INSERT INTO report_prefs(student, weekly_email) VALUES ('s1', 1)")

    def go(m):
        gate.wait()
        m.email_weekly(Mailer(), Notes(), "https://x", NOW)
    t = [threading.Thread(target=go, args=(m,)) for m in mems]
    [x.start() for x in t]
    [x.join() for x in t]
    assert sent == ["s1@x.co"]

    class Failing(Mailer):
        def send(self, *a, **k):
            return False
    with a.tx() as c:
        c.execute("UPDATE report_prefs SET last_email_week=NULL")
    assert mems[0].email_weekly(Failing(), Notes(), "https://x", NOW)["sent"] == 0
    assert a.one("SELECT last_email_week FROM report_prefs")["last_email_week"] is None   # claim returned
