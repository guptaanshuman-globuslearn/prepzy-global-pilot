-- v0.19.1: one claim per daily job per UTC day (jobs.py, scripts/daily_jobs.py), so several scheduler
-- copies on one database run a job once. No student data.
-- status: running | done | failed
CREATE TABLE IF NOT EXISTS job_runs (
  job TEXT NOT NULL, day TEXT NOT NULL, owner TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'running',
  attempts INTEGER NOT NULL DEFAULT 1, lease_until REAL NOT NULL,
  started TEXT NOT NULL DEFAULT (datetime('now')), finished TEXT,
  PRIMARY KEY (job, day));
