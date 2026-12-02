"""Daily job runner: one small loop that runs each registered job once per UTC day.

    python scripts/daily_jobs.py                  # loop forever, jobs due from 02:00 UTC
    python scripts/daily_jobs.py --hour 5         # due from 05:00 UTC
    python scripts/daily_jobs.py --once           # run every job now, exit non-zero if one failed
    python scripts/daily_jobs.py --list           # show the registered jobs

Used by the `scheduler` service in docker-compose.yml (same image as the app, no cron daemon).

Several copies are safe: before a job runs, the runner takes a database claim for (job, UTC day) in
`job_runs` (prepzy_check/jobs.py, migration 0012). Only the copy that gets the claim runs the job; a
`done` claim is never taken again that day, by any copy or after a restart; a failed run, or a runner
that died (lease expired), is retried up to --max-attempts times in the day. `--once` runs the jobs
now without a claim (a deliberate manual run). Jobs must still be safe to run twice: the weekly email
claims each student's week before sending (memory.py). Each job runs in its own process with a
timeout, so a crash or a hang in one job never stops the loop or the other jobs.

Jobs:
  weekly-learning-memory-email  `python -m prepzy_check.memory`: sends the opted-in weekly email;
                                each student gets at most one per ISO week (report_prefs.
                                last_email_week), so running it daily is the intended use.
  review-reminder-email         `python -m prepzy_check.review_reminders`: one "you have N reviews due"
                                email per student per UTC day (review_reminders.last_sent_day,
                                migration 0036); PREPZY_REVIEW_REMINDER_EMAIL=0 turns it off.
Not here on purpose: the data-retention purge has no command-line entry point; it runs inside
every app process (retention.purge_loop, every 10 minutes, and once at start-up). If it gets one,
add it below as another Job.
"""

from __future__ import annotations

import argparse
import logging
import signal
import subprocess
import sys
import threading
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta, timezone

log = logging.getLogger("prepzy.daily_jobs")


@dataclass(frozen=True)
class Job:
    name: str
    argv: tuple[str, ...]           # run with the scheduler's own Python interpreter
    timeout_seconds: int = 1800


JOBS: tuple[Job, ...] = (
    Job("weekly-learning-memory-email", ("-m", "prepzy_check.memory")),
    # owner decision D8: pause the transcription V2 rollout when students correct too many read lines
    Job("transcription-v2-auto-pause", ("-m", "prepzy_check.flags", "--check-transcription")),
    Job("checker-v2-kill-switch", ("-m", "prepzy_check.flags", "--check-checker-v2")),
    # release checklist B4: one "reviews due" email per student per UTC day (off: PREPZY_REVIEW_REMINDER_EMAIL=0)
    Job("review-reminder-email", ("-m", "prepzy_check.review_reminders")),
)


@dataclass
class JobState:
    """What the runner knows about one job for the current UTC day."""
    day: date | None = None         # the UTC day `done`/`attempts` refer to
    done: bool = False
    attempts: int = 0
    retry_at: datetime | None = None
    history: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- pure scheduling logic
def run_time(day: date, hour: int) -> datetime:
    """The moment on `day` from which the daily jobs are due (UTC)."""
    return datetime.combine(day, time(hour=hour), tzinfo=timezone.utc)


def roll_over(state: JobState, now: datetime) -> JobState:
    """A new UTC day starts with a clean slate."""
    today = now.astimezone(timezone.utc).date()
    if state.day != today:
        return JobState(day=today, history=state.history)
    return state


def is_due(state: JobState, now: datetime, hour: int, max_attempts: int) -> bool:
    """True when the job should run now: past today's hour, not yet done today, attempts left,
    and any retry back-off has passed. A runner started after the hour catches up at once."""
    now = now.astimezone(timezone.utc)
    state = roll_over(state, now)
    if state.done or state.attempts >= max_attempts:
        return False
    if now < run_time(now.date(), hour):
        return False
    return state.retry_at is None or now >= state.retry_at


def record(state: JobState, now: datetime, ok: bool, retry_minutes: int) -> JobState:
    """State after one attempt at `now`."""
    state = roll_over(state, now)
    return replace(state, attempts=state.attempts + 1, done=ok,
                   retry_at=None if ok else now + timedelta(minutes=retry_minutes),
                   history=(state.history + [f"{now.isoformat()} {'ok' if ok else 'failed'}"])[-20:])


def next_wake(states: dict[str, JobState], now: datetime, hour: int, max_attempts: int,
              poll_seconds: int) -> float:
    """Seconds to sleep before looking again: until the earliest moment a job can become due,
    never more than poll_seconds (so clock changes and long sleeps stay harmless), never < 1."""
    now = now.astimezone(timezone.utc)
    candidates = []
    for st in states.values():
        st = roll_over(st, now)
        if st.done or st.attempts >= max_attempts:
            candidates.append(run_time(now.date() + timedelta(days=1), hour))
        elif now < run_time(now.date(), hour):
            candidates.append(run_time(now.date(), hour))
        elif st.retry_at is not None and now < st.retry_at:
            candidates.append(st.retry_at)
        else:
            candidates.append(now)
    soonest = min(candidates) if candidates else now + timedelta(seconds=poll_seconds)
    return float(max(1, min(poll_seconds, (soonest - now).total_seconds())))


# ---------------------------------------------------------------- side effects
def run_job(job: Job) -> bool:
    """Run one job in its own process. Output goes straight to the container log."""
    started = datetime.now(timezone.utc)
    try:
        proc = subprocess.run([sys.executable, *job.argv], timeout=job.timeout_seconds, check=False)
        ok = proc.returncode == 0
        log.log(logging.INFO if ok else logging.ERROR, "daily job %s finished: exit=%s seconds=%.1f",
                job.name, proc.returncode, (datetime.now(timezone.utc) - started).total_seconds())
    except subprocess.TimeoutExpired:
        ok = False
        log.error("daily job %s timed out after %ss", job.name, job.timeout_seconds)
    except Exception as exc:                       # never let one job stop the loop
        ok = False
        log.error("daily job %s could not run: %s", job.name, type(exc).__name__)
    return ok


def tick(jobs, states: dict[str, JobState], now: datetime, hour: int, max_attempts: int,
         retry_minutes: int, runner=run_job, claims=None) -> list[str]:
    """Run every job that is due at `now`; returns the names that ran. `runner` is injectable.
    `claims` is (store, owner): with it, a job runs only when this copy wins the database claim."""
    ran = []
    for job in jobs:
        st = roll_over(states.get(job.name, JobState()), now)
        states[job.name] = st
        if not is_due(st, now, hour, max_attempts):
            continue
        day = now.date().isoformat()
        if claims is not None:
            from prepzy_check import jobs as job_claims
            store, owner = claims
            if not job_claims.claim(store, job.name, day, owner, lease_seconds=job.timeout_seconds + 300,
                                    max_attempts=max_attempts):
                # another copy ran it (or is running it): nothing to do here until tomorrow or a retry
                states[job.name] = replace(st, retry_at=now + timedelta(minutes=retry_minutes))
                continue
        ok = runner(job)
        if claims is not None:
            job_claims.finish(claims[0], job.name, day, claims[1], ok)
        states[job.name] = record(st, now, ok, retry_minutes)
        ran.append(job.name)
        if not ok and states[job.name].attempts >= max_attempts:
            log.error("daily job %s failed %s times today; giving up until tomorrow",
                      job.name, max_attempts)
    return ran


def _configure_logging() -> None:
    try:
        from prepzy_check.observability import configure_logging
        configure_logging()
    except Exception:                              # still log if the package is unavailable
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--hour", type=int, default=2, help="UTC hour from which jobs are due (0-23)")
    ap.add_argument("--poll-seconds", type=int, default=60)
    ap.add_argument("--retry-minutes", type=int, default=60)
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--once", action="store_true", help="run every job now and exit")
    ap.add_argument("--list", action="store_true", help="print the registered jobs and exit")
    a = ap.parse_args(argv)
    if not 0 <= a.hour <= 23:
        ap.error("--hour must be 0-23")
    if a.list:
        for j in JOBS:
            print(f"{j.name}: python {' '.join(j.argv)} (timeout {j.timeout_seconds}s)")
        return 0
    _configure_logging()
    if a.once:
        return 0 if all([run_job(j) for j in JOBS]) else 1

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    states: dict[str, JobState] = {}
    claims = None
    try:                                           # the same database the app uses (DATABASE_URL / PREPZY_DB)
        import secrets
        from prepzy_check.db import Store
        claims = (Store(), "sched-" + secrets.token_hex(6))
    except Exception as exc:                       # no database: run unclaimed, as a single copy must
        log.error("daily jobs scheduler has no database for claims (%s); run ONE copy only",
                  type(exc).__name__)
    log.info("daily jobs scheduler started: hour=%02d:00 UTC jobs=%s", a.hour,
             ",".join(j.name for j in JOBS))
    while not stop.is_set():
        try:
            now = datetime.now(timezone.utc)
            tick(JOBS, states, now, a.hour, a.max_attempts, a.retry_minutes, claims=claims)
            wait = next_wake(states, datetime.now(timezone.utc), a.hour, a.max_attempts,
                             a.poll_seconds)
        except Exception as exc:                   # survive anything; look again shortly
            log.error("daily jobs scheduler loop error: %s", type(exc).__name__)
            wait = float(a.poll_seconds)
        stop.wait(wait)
    log.info("daily jobs scheduler stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
