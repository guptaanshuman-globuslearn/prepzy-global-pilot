-- v0.17: learning memory (memory.py). report_prefs is student data: the opt-in for the weekly
-- "what you no longer get wrong" email (default off) and the last ISO week emailed.
-- Covered by erasure.py (DELETE) and the export; kept while the account lives.
CREATE TABLE IF NOT EXISTS report_prefs (
  student TEXT PRIMARY KEY, weekly_email INTEGER NOT NULL DEFAULT 0, last_email_week TEXT,
  updated TEXT NOT NULL DEFAULT (datetime('now')));
