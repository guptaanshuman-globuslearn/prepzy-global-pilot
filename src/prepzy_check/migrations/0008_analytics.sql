-- v0.18: privacy-safe product analytics (analytics.py). One row per allow-listed event.
-- `subject` is a keyed hash of the student id (never the raw id); there is no IP, user agent, URL,
-- free text or device column. Student-linked: erasure.py deletes rows by recomputing the hash
-- (erasure.PSEUDONYMOUS), the export includes them, retention.py deletes rows older than 13 months.
CREATE TABLE IF NOT EXISTS analytics_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT NOT NULL, event TEXT NOT NULL,
  props TEXT NOT NULL DEFAULT '{}', at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS analytics_events_subject ON analytics_events(subject, event, at);
CREATE INDEX IF NOT EXISTS analytics_events_event ON analytics_events(event, at);
