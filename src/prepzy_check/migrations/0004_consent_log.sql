-- v0.16: append-only record of optional consents (marketing email), see marketing.py.
-- Student-keyed: covered by erasure.py (COVERAGE) and by the export.
CREATE TABLE IF NOT EXISTS consent_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, purpose TEXT NOT NULL,
  granted INTEGER NOT NULL, at TEXT NOT NULL, text_version TEXT NOT NULL, source TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS consent_log_student ON consent_log(student, purpose, id);
