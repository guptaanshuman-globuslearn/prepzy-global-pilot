-- v0.22: mathematics handwriting transcription (transcribe/, docs/54_MATH_TRANSCRIPTION.md).
-- Student data: every table carries `student` and is covered by erasure.py, the export and retention.py
-- (whole submissions are deleted after PREPZY_TRANSCRIPTION_RETENTION_DAYS, default 30).
-- Original uploads are stored base64 in TEXT so one statement works on SQLite and PostgreSQL; move them to
-- object storage before volume makes the database the wrong place for them.

-- One upload by one student: photos and/or PDF pages of one piece of working.
CREATE TABLE IF NOT EXISTS tx_submissions (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, question_id TEXT,
  question_text TEXT, modality TEXT NOT NULL, status TEXT NOT NULL,
  unit_state TEXT NOT NULL DEFAULT 'held',             -- held | used | refunded (the prepaid check unit)
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tx_submissions_student ON tx_submissions(student, created);
CREATE INDEX IF NOT EXISTS tx_submissions_created ON tx_submissions(created);

-- L0: the original bytes, unchanged, with their SHA-256.
CREATE TABLE IF NOT EXISTS tx_assets (
  id TEXT PRIMARY KEY, submission_id TEXT NOT NULL, student TEXT NOT NULL, asset_index INTEGER NOT NULL,
  media_type TEXT NOT NULL, size_bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, data_b64 TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tx_assets_submission ON tx_assets(submission_id, asset_index);

-- Derived page views and the transform from view coordinates back to the original frame.
CREATE TABLE IF NOT EXISTS tx_pages (
  id TEXT PRIMARY KEY, submission_id TEXT NOT NULL, student TEXT NOT NULL, page_index INTEGER NOT NULL,
  asset_id TEXT NOT NULL, source_page INTEGER, original_width INTEGER NOT NULL, original_height INTEGER NOT NULL,
  view_width INTEGER NOT NULL, view_height INTEGER NOT NULL, transform_json TEXT NOT NULL,
  quality_json TEXT NOT NULL DEFAULT '{}', view_b64 TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tx_pages_submission ON tx_pages(submission_id, page_index);

-- L1: one recognition run per page per reader. Append-only: a re-read is a new run.
CREATE TABLE IF NOT EXISTS tx_runs (
  id TEXT PRIMARY KEY, submission_id TEXT NOT NULL, student TEXT NOT NULL, page_index INTEGER NOT NULL,
  reader TEXT NOT NULL, model TEXT, config_json TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL,
  error TEXT, latency_ms INTEGER, created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tx_runs_submission ON tx_runs(submission_id, page_index);

-- L1: candidate readings of each line, ranked as the reader gave them. score_type names what the score is.
CREATE TABLE IF NOT EXISTS tx_candidates (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, submission_id TEXT NOT NULL,
  student TEXT NOT NULL, line_key TEXT NOT NULL, rank INTEGER NOT NULL, latex TEXT NOT NULL,
  checkable TEXT, score REAL, score_type TEXT NOT NULL, anchor_json TEXT NOT NULL DEFAULT '{}',
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tx_candidates_run ON tx_candidates(run_id, line_key, rank);

-- L2 + L3: versioned transcriptions. A confirmation or an edit is a new row; rows are never updated.
CREATE TABLE IF NOT EXISTS tx_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, submission_id TEXT NOT NULL, student TEXT NOT NULL,
  version_no INTEGER NOT NULL, parent_no INTEGER, method TEXT NOT NULL, actor TEXT NOT NULL,
  lines_json TEXT NOT NULL, structures_json TEXT NOT NULL DEFAULT '[]', parser_version TEXT NOT NULL,
  status TEXT NOT NULL, created TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (submission_id, version_no));

-- L4 link: which exact version was checked, and its result. A newer version makes older results stale.
CREATE TABLE IF NOT EXISTS tx_handoffs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, submission_id TEXT NOT NULL, student TEXT NOT NULL,
  version_no INTEGER NOT NULL, signature TEXT NOT NULL, verifier_version TEXT NOT NULL,
  check_id TEXT, result_json TEXT, stale INTEGER NOT NULL DEFAULT 0,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tx_handoffs_submission ON tx_handoffs(submission_id, version_no);
