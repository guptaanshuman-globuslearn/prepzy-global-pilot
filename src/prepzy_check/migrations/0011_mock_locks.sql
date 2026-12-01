-- v0.19: cross-process exclusion for a mock exam's read-modify-write (mocks.py _exclusive).
-- One row per exam being changed right now; deleted on release, expired rows are taken over.
-- No student column: holds an exam id, a random owner token and an expiry.
CREATE TABLE IF NOT EXISTS mock_locks (
  mock_id TEXT PRIMARY KEY, owner TEXT NOT NULL, expires REAL NOT NULL);
