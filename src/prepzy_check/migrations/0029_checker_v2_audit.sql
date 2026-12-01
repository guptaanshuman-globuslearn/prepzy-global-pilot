-- Checker v2 staged rollout (docs/59 section 9): the reviewed outcome of a judged off-bank check. A review is what
-- turns a verdict into a counted "wrong verdict" (the checker said incorrect and the working was right, or the line it
-- named was true) or a "false alarm" (the checker said correct and the working was wrong). Any UNRESOLVED row of either
-- kind halts the rollout (flags.Flags.check_checker_v2) and blocks the next stage.
--   evidence_id  the offbank_evidence row that was reviewed (an opaque id; there is no student column here, so the audit
--                survives an erasure and holds nothing personal)
--   outcome      wrong_verdict | false_alarm | confirmed
--   resolved     0 until staff record the cause and the fix; only then may a halted rollout be resumed
CREATE TABLE IF NOT EXISTS checker_v2_audit (
  id TEXT PRIMARY KEY, evidence_id TEXT NOT NULL, outcome TEXT NOT NULL
    CHECK (outcome IN ('wrong_verdict','false_alarm','confirmed')),
  source TEXT NOT NULL, reviewer TEXT NOT NULL, note TEXT, checker_version TEXT,
  resolved INTEGER NOT NULL DEFAULT 0, resolved_by TEXT, resolved_note TEXT, resolved_at TEXT,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS cva_open ON checker_v2_audit(resolved, outcome);
CREATE UNIQUE INDEX IF NOT EXISTS cva_once ON checker_v2_audit(evidence_id, outcome);
