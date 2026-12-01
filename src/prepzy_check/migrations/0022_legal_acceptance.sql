-- Session 1 (consent and legal): every acceptance of the Terms and the Privacy notice, and every research-consent
-- choice, as an append-only record (who, which document, which version, accepted or declined, how, when).
-- The latest row per (student, document) is the student's current position. Student data: erasure.py deletes it.
CREATE TABLE IF NOT EXISTS legal_acceptance (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL,
  document TEXT NOT NULL,                       -- terms | privacy | research
  version TEXT NOT NULL, accepted INTEGER NOT NULL,
  method TEXT NOT NULL,                         -- signup_checkbox | settings | reaccept_prompt
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS legal_acceptance_student ON legal_acceptance (student, document, id);
