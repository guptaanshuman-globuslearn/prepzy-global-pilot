-- Freeze exception (owner, 30 Nov 2026): the first-week watch list needs the abstention ("take another look") rate by
-- exam AND input mode. check_outcomes (0031) has no exam column and its primary key cannot change in place, so the
-- same daily counts are also kept per exam section here. Counts only, never the working. Student data: erasure deletes
-- it, retention.py removes rows after CHECK_OUTCOME_DAYS. cartridge is 'off_bank' for a question outside the bank.
CREATE TABLE IF NOT EXISTS check_outcomes_exam (
  student TEXT NOT NULL, day TEXT NOT NULL, cartridge TEXT NOT NULL, verdict TEXT NOT NULL, input_mode TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (student, day, cartridge, verdict, input_mode));
CREATE INDEX IF NOT EXISTS check_outcomes_exam_day ON check_outcomes_exam (day);
