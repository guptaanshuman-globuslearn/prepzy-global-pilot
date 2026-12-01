-- Round 5 (A5, A6): funnel events, learning outcomes, the demo hand-off and upgrade-prompt frequency.
-- funnel_events and funnel_outcomes hold a pseudonymous `subject` (the same keyed hash as analytics_events, never the
-- raw student id), allow-listed enums only, no free text, no IP, no URL. Both are in erasure.PSEUDONYMOUS (deleted by
-- recomputing the key, exported), and retention.py deletes them after FUNNEL_DAYS. funnel_outcomes is DERIVED from the
-- learning ledger (learning_events), never from a click, and is a separate table from the engagement events.
-- demo_attempts (source='demo') and upgrade_prompts are keyed on `student`: erasure, export and retention cover them.
CREATE TABLE IF NOT EXISTS funnel_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, anon_id TEXT, event TEXT NOT NULL, exam TEXT,
  props TEXT NOT NULL DEFAULT '{}', at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS funnel_events_subject ON funnel_events(subject, event, at);
CREATE INDEX IF NOT EXISTS funnel_events_event ON funnel_events(event, at);
CREATE TABLE IF NOT EXISTS funnel_outcomes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, outcome TEXT NOT NULL, exam TEXT,
  ledger_event TEXT NOT NULL, props TEXT NOT NULL DEFAULT '{}', at TEXT NOT NULL, UNIQUE (subject, outcome));
CREATE INDEX IF NOT EXISTS funnel_outcomes_outcome ON funnel_outcomes(outcome, at);
-- One checked demo attempt per (account, sample): the static pre-sign-up demo result, source 'demo'. It is never
-- written to attempts or learning_events, so it can never count as independent mastery evidence.
CREATE TABLE IF NOT EXISTS demo_attempts (
  student TEXT NOT NULL, sample_id TEXT NOT NULL, exam TEXT NOT NULL, outcome TEXT NOT NULL,
  first_wrong_line INTEGER, misconception_id TEXT, ran_at TEXT, source TEXT NOT NULL DEFAULT 'demo',
  created TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (student, sample_id));
-- Upgrade prompts shown: server-side frequency limits read this (one prompt per trigger and reference, ever).
CREATE TABLE IF NOT EXISTS upgrade_prompts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, trigger TEXT NOT NULL, ref TEXT NOT NULL, exam TEXT,
  shown_at TEXT NOT NULL, dismissed_at TEXT, UNIQUE (student, trigger, ref));
CREATE INDEX IF NOT EXISTS upgrade_prompts_student ON upgrade_prompts(student, shown_at);
