-- Daily verdict counts per student (closed-pilot monitor, cms_control_routes.pilot_students). check_attempts keeps a
-- check's full result for one day only; this keeps just how many checks ended in each verdict, per day and input mode,
-- so the pilot can see where the checker could not decide. No working, question text or reading is stored.
-- Student data: keyed on `student`, so erasure deletes it and the export lists it; retention.py deletes rows after
-- CHECK_OUTCOME_DAYS.
CREATE TABLE IF NOT EXISTS check_outcomes (
  student TEXT NOT NULL, day TEXT NOT NULL, verdict TEXT NOT NULL, input_mode TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (student, day, verdict, input_mode));
CREATE INDEX IF NOT EXISTS check_outcomes_day ON check_outcomes (day);
