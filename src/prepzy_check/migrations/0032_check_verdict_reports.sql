-- "This verdict looks wrong" on a check result (closed pilot, freeze brief M4): the pilot's false-wrong signal.
-- One row per report: the student's own check as Prepzy recorded it (question, working lines, verdict, input mode)
-- and an optional short note. Student data: erasure deletes it, the export lists it, retention.py deletes rows after
-- VERDICT_REPORT_DAYS. Staff read it in the CMS (support.lookup, every view audited).
CREATE TABLE IF NOT EXISTS check_verdict_reports (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, check_id TEXT NOT NULL, cartridge TEXT, question_id TEXT,
  input_mode TEXT, verdict TEXT NOT NULL, working TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open', created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE UNIQUE INDEX IF NOT EXISTS check_verdict_reports_one ON check_verdict_reports (student, check_id);
CREATE INDEX IF NOT EXISTS check_verdict_reports_created ON check_verdict_reports (created);
