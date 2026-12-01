-- v0.22.1 dev(6) review P1: one logical check = one record in every store. A check submission carries an attempt
-- key (made by the app when the student submits; a photo ticket or a transcription version is its own key). The
-- first request with a key does the work; a retry with the same key gets the stored result, and nothing is counted
-- again in attempts, learning_events, the skill profile or analytics. A later, deliberate re-submission gets a
-- new key and counts as a new attempt.
-- Student data (holds the check result, which quotes the working): erasure.py deletes it; retention.py deletes
-- rows after CHECK_ATTEMPT_DAYS (a retry window, not a history: the history is attempts / learning_events).
CREATE TABLE IF NOT EXISTS check_attempts (
  student TEXT NOT NULL, attempt_key TEXT NOT NULL, input_mode TEXT NOT NULL, cartridge TEXT,
  question_id TEXT, result_json TEXT, attempt_row INTEGER,
  created TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (student, attempt_key));
