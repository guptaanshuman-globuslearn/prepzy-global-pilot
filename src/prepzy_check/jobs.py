"""Database claims for scheduled jobs (migration 0012): a job runs once per UTC day however many
scheduler copies share the database.

    claim(store, job, day, owner, lease_seconds, max_attempts) -> True when this caller may run the job now
    finish(store, job, day, owner, ok)

A claim is one row keyed (job, day). It is taken by INSERT; a row that is `failed`, or `running` past
its lease (the runner died), is taken over by a conditional UPDATE, up to `max_attempts` in the day.
A `done` row is never taken again. Both statements are atomic on SQLite and PostgreSQL.
"""

from __future__ import annotations

import time

from prepzy_check.db import Store


def claim(store: Store, job: str, day: str, owner: str, *, lease_seconds: float = 3600,
          max_attempts: int = 3, now: float | None = None) -> bool:
    now = time.time() if now is None else now
    with store.tx() as c:
        row = c.execute("SELECT status, attempts, lease_until FROM job_runs WHERE job=? AND day=?",
                        (job, day)).fetchone()
        if row is None:
            c.execute("INSERT INTO job_runs(job, day, owner, lease_until) VALUES (?,?,?,?)",
                      (job, day, owner, now + lease_seconds))
            return True
        retry = row["status"] == "failed" or (row["status"] == "running" and row["lease_until"] < now)
        if not retry or row["attempts"] >= max_attempts:
            return False
        c.execute("UPDATE job_runs SET owner=?, status='running', attempts=attempts+1, lease_until=?, "
                  "finished=NULL WHERE job=? AND day=?", (owner, now + lease_seconds, job, day))
        return True


def finish(store: Store, job: str, day: str, owner: str, ok: bool) -> None:
    with store.tx() as c:
        c.execute("UPDATE job_runs SET status=?, finished=datetime('now') WHERE job=? AND day=? AND owner=?",
                  ("done" if ok else "failed", job, day, owner))

