-- Backlog 1 Dec 2026, section 5 (memory and personalisation, personal.py). Both tables are student data: erasure.py
-- deletes them (COVERAGE), the export lists them, and neither holds free text.
--   mistake_spacing  behind the mistake_spacing flag (off by default): where a fixed pattern's retention ladder
--                    (1, 3, 7, 21 days) restarts after a failed check, one step back. No row = start of the ladder.
--   memory_resets    the student's own "reset what Prepzy remembers": when, and how many rows each table lost (counts
--                    only). Read-outs ignore answers before the latest reset, and the ledger reconciliation never
--                    replays them.
CREATE TABLE IF NOT EXISTS mistake_spacing (
  mistake_id TEXT PRIMARY KEY, student TEXT NOT NULL, start_step INTEGER NOT NULL DEFAULT 0,
  updated TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS memory_resets (
  student TEXT NOT NULL, at TEXT NOT NULL, counts TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS memory_resets_student ON memory_resets (student, at);
