-- Release checklist B4 (1 Dec 2026): the daily "reviews due" email (review_reminders.py). Student data: one row per
-- student who changed the preference or was emailed. `email` is the student's own choice (NULL = the default: on for
-- adults, off for possible minors and unknown ages); `last_sent_day` (UTC date) keeps it to one email per day and makes
-- a rerun of the job send nothing. Covered by erasure.py (DELETE) and the export; kept while the account lives.
CREATE TABLE IF NOT EXISTS review_reminders (
  student TEXT PRIMARY KEY, email INTEGER, last_sent_day TEXT,
  updated TEXT NOT NULL DEFAULT (datetime('now')));
