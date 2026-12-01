-- Task 6 (docs/59 section 4e): learning evidence for a check on a question that is NOT in the bank. Such a check has no
-- bank item id, so it never reached the learning ledger; this table is its record, whatever the input (typed, photo,
-- confirmed transcription, writing pad).
--   attempt_id        canonical and idempotent: a hash of the question and the working as read, so a retry, a repeat, or
--                     the same working typed and photographed is ONE attempt; UNIQUE per student
--   question_hash     SHA-256 of the canonical question text, kept for the life of the account
--   question_text     the typed question, kept only for OFFBANK_TEXT_DAYS (retention.py sets it to NULL after that) so
--                     the student's own repair and practice can quote it; never in the research export
--   error_line_text   the first proven wrong line the student wrote, same retention as question_text
--   proven_error      JSON: the proven wrong step (line, basis, the violated relation); separate from diagnosis
--   diagnosis         JSON: a possible misconception (id, rule, reproduced answer); evidence is always 'suspected'
--   skill/skill_source/mapping  a WEAK mapping from the misconception library; it never raises mastery (it only
--                     names the pattern for remediation). NULL when no misconception was reproduced
--   independent       0 for guided or hinted work, which is never independent evidence
--   mistake_id        the mistakes record, created only when code reproduced the student's wrong answer
-- Student data: erasure.py deletes it, the export includes it (every column), retention.py nulls the two text columns.
CREATE TABLE IF NOT EXISTS offbank_evidence (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, attempt_id TEXT NOT NULL, input_mode TEXT NOT NULL, cartridge TEXT,
  question_hash TEXT NOT NULL, question_text TEXT, working_hash TEXT NOT NULL, verdict TEXT NOT NULL,
  checker_version TEXT, prompt_version TEXT, rule_version TEXT, error_line_text TEXT,
  proven_error TEXT, diagnosis TEXT, skill TEXT, skill_source TEXT, mapping TEXT,
  independent INTEGER NOT NULL DEFAULT 1, assisted_by TEXT, mistake_id TEXT, event_id TEXT,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE UNIQUE INDEX IF NOT EXISTS oe_attempt ON offbank_evidence(student, attempt_id);
CREATE INDEX IF NOT EXISTS oe_student ON offbank_evidence(student, created);
