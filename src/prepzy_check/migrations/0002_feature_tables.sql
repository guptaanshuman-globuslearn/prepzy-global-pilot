-- 0002 feature tables that modules used to create lazily (mocks, essays, goals, learning,
-- notifications, assistant chat, email verification). The modules still run the same
-- IF NOT EXISTS statements; tests/test_migrations.py proves they are no-ops after this file.


-- mocks (mocks.py)
CREATE TABLE IF NOT EXISTS mocks (id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL DEFAULT (datetime('now')), finished TEXT);

-- essays (writing.py)
CREATE TABLE IF NOT EXISTS essays (id TEXT PRIMARY KEY, student TEXT NOT NULL, prompt_id TEXT NOT NULL, text TEXT NOT NULL DEFAULT '', seconds REAL NOT NULL DEFAULT 0, submitted INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL DEFAULT (datetime('now')), updated TEXT NOT NULL DEFAULT (datetime('now')));

-- goals (intelligence.py)
CREATE TABLE IF NOT EXISTS goals (student TEXT PRIMARY KEY, exam TEXT NOT NULL, target REAL, test_date TEXT, hours_per_week REAL NOT NULL DEFAULT 6, updated TEXT NOT NULL DEFAULT (datetime('now')));

-- learning events and mistakes (learning.py)
CREATE TABLE IF NOT EXISTS learning_events (
      id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, skill TEXT,
      item_id TEXT, kind TEXT NOT NULL, correct INTEGER, response TEXT, misconception TEXT,
      evidence TEXT, independent INTEGER, hint_level INTEGER, mistake_id TEXT,
      parent_event TEXT, detail TEXT, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS le_student ON learning_events(student, at);
CREATE INDEX IF NOT EXISTS le_mistake ON learning_events(mistake_id, at);
CREATE TABLE IF NOT EXISTS mistakes (
      id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, skill TEXT NOT NULL,
      misconception TEXT, evidence TEXT NOT NULL, state TEXT NOT NULL,
      occurrences INTEGER NOT NULL DEFAULT 1, distinct_items TEXT NOT NULL DEFAULT '[]',
      streak INTEGER NOT NULL DEFAULT 0, review_due TEXT, reopened INTEGER NOT NULL DEFAULT 0,
      origin_item TEXT, origin_event TEXT, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
      mastered_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS mistakes_key ON mistakes(student, cartridge, skill, misconception);

-- notifications (notifications.py)
CREATE TABLE IF NOT EXISTS notifications (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, kind TEXT NOT NULL, category TEXT NOT NULL,
  priority TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, action TEXT,
  reason TEXT, dedupe TEXT, channels TEXT NOT NULL DEFAULT '["in_app"]',
  created TEXT NOT NULL, deliver_after TEXT NOT NULL, expires TEXT, read_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS notif_dedupe ON notifications(student, dedupe);
CREATE INDEX IF NOT EXISTS notif_student ON notifications(student, deliver_after);
CREATE TABLE IF NOT EXISTS notification_prefs (
  student TEXT PRIMARY KEY, reminders INTEGER NOT NULL DEFAULT 1,
  progress INTEGER NOT NULL DEFAULT 1, quiet_start INTEGER NOT NULL DEFAULT 21,
  quiet_end INTEGER NOT NULL DEFAULT 7, tz_minutes INTEGER NOT NULL DEFAULT 330,
  daily_cap INTEGER NOT NULL DEFAULT 2, snooze_until TEXT);

-- assistant chat (assistant.py)
CREATE TABLE IF NOT EXISTS assistant_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, thread TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, source TEXT, interrupted INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS assistant_thread ON assistant_messages(student, thread, id);

-- email verification (verification.py)
CREATE TABLE IF NOT EXISTS email_verifications (token_hash TEXT PRIMARY KEY, student TEXT, email TEXT NOT NULL, payload TEXT, kind TEXT NOT NULL, expires INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0);
