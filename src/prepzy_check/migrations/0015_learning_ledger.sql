-- v0.22.1 learning-engine phase 1a (docs/learning-engine/01_CURRENT_ARCHITECTURE.md, findings E2-E4).
-- learning_events becomes a true append-only ledger:
--   context_mistake  the remediation record an item was served/answered under (NULL for practice, mocks,
--                    checks). mistake_id stays "the record this evidence belongs to" and is now written once,
--                    at insert, instead of being UPDATEd afterwards.
--   idem             server-derived idempotency key of the logical attempt (practice attempt id, mock+item,
--                    check hash, remediation mistake+item); unique per student, so a retry counts once.
-- Student data: same table, already covered by erasure.py, the export and retention.py.
ALTER TABLE learning_events ADD COLUMN context_mistake TEXT;
ALTER TABLE learning_events ADD COLUMN idem TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS le_idem ON learning_events(student, idem);
CREATE INDEX IF NOT EXISTS le_context ON learning_events(context_mistake, at);

-- Reconciliation watermark: attempts stored before this migration have no idempotent learning event and are
-- never replayed (they were observed by the old code path). No student column.
CREATE TABLE IF NOT EXISTS learning_ledger_meta (name TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO learning_ledger_meta(name, value)
  SELECT 'reconcile_after_attempt', CAST(COALESCE(MAX(id), 0) AS TEXT) FROM attempts;
