-- In-app ratings and student reviews (1 Dec 2026, owner request): "How helpful was this?" after a fix or twin success and
-- at the end of a practice session. One row per student per UTC day (asked at most once a day; a skip is stored as a
-- row with rating NULL so it also counts as asked). Student data: erasure deletes it, the export lists it, retention.py
-- deletes rows after FEEDBACK_RATING_DAYS. Staff read averages (adults only, small groups hidden), comments (support,
-- every view audited) and, for the Owner only, consented comments with an audited Approve-for-site toggle.
CREATE TABLE IF NOT EXISTS feedback_ratings (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, day TEXT NOT NULL, rating INTEGER, comment TEXT NOT NULL DEFAULT '',
  screen TEXT NOT NULL, exam TEXT, input_mode TEXT,
  site_approved INTEGER NOT NULL DEFAULT 0, approved_by TEXT, approved_at TEXT,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE UNIQUE INDEX IF NOT EXISTS feedback_ratings_one_a_day ON feedback_ratings (student, day);
CREATE INDEX IF NOT EXISTS feedback_ratings_created ON feedback_ratings (created);
-- The student's own consent to quote their comment on the Prepzy website (first name and exam only). Off by default;
-- refused for possible minors and unknown ages. Withdrawing it clears every site approval. Kept while the account
-- lives; erasure deletes it; the export lists it.
CREATE TABLE IF NOT EXISTS feedback_publish_consent (
  student TEXT PRIMARY KEY, consent INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL DEFAULT (datetime('now')));
