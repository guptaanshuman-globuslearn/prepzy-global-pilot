-- v0.22.1 Round 1 (Final brief s9/s19): one canonical remediation episode per attempt to fix a pattern.
-- A mistake record (learning.mistakes) can be fixed, come back and be fixed again; each attempt to fix it is its
-- own episode, so the history of what support was given is never overwritten.
--   reason       first | recurred
--   state        open | completed (mastered) | superseded (the pattern came back during or after it)
-- learning_events.episode_id links every serve, hint, repair, attempt and diagnosis to its episode.
-- Student data: erasure.py deletes, the export includes, retention keeps it with the account (as learning_events).
CREATE TABLE IF NOT EXISTS remediation_episodes (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, mistake_id TEXT NOT NULL, cartridge TEXT NOT NULL, skill TEXT NOT NULL,
  misconception TEXT, number INTEGER NOT NULL, reason TEXT NOT NULL, state TEXT NOT NULL,
  opened_at TEXT NOT NULL, opened_event TEXT, closed_at TEXT, close_reason TEXT, rules_version TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS re_mistake ON remediation_episodes(mistake_id, number);
CREATE INDEX IF NOT EXISTS re_student ON remediation_episodes(student, opened_at);
ALTER TABLE learning_events ADD COLUMN episode_id TEXT;
