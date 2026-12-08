-- 0040 (8 Dec 2026): one goal per exam. `goals` kept a single row per student, so switching from SAT to GRE carried the
-- SAT test date and target into the GRE plan. `exam_goals` holds the date, target and weekly hours for each exam the
-- student prepares for; `goals` stays as the student's active goal (the exam they last set a goal for), so every
-- existing reader keeps working. Existing goals are copied across once. Student data: erasure.py deletes it, the export
-- lists it, kept while the account lives.
CREATE TABLE IF NOT EXISTS exam_goals (
  student TEXT NOT NULL, exam TEXT NOT NULL, target REAL, test_date TEXT,
  hours_per_week REAL NOT NULL DEFAULT 6, updated TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (student, exam));
INSERT INTO exam_goals (student, exam, target, test_date, hours_per_week, updated)
  SELECT student, exam, target, test_date, hours_per_week, updated FROM goals
  WHERE NOT EXISTS (SELECT 1 FROM exam_goals e WHERE e.student = goals.student AND e.exam = goals.exam);
