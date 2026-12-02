-- D45 (owner, 2 Dec 2026): the pilot keeps a student's handwritten solution images only with a separate, explicit
-- opt-in (handwriting_optin.py). Off unless the student turns it on; offered to adults only (possible minors and unknown
-- ages never see it). Append-only: every choice is one row with the text version shown and the time; the latest row per
-- student is the current position. Student data: erasure.py deletes it, the export lists it, kept while the account lives.
CREATE TABLE IF NOT EXISTS handwriting_image_optin (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL,
  accepted INTEGER NOT NULL,                     -- 1 = keep my pages for 12 months, 0 = no / withdrawn
  text_version TEXT NOT NULL,                    -- handwriting_optin.TEXT_VERSION shown with the choice
  method TEXT NOT NULL,                          -- review_screen | settings
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS handwriting_image_optin_student ON handwriting_image_optin (student, id);
-- Set at upload when the student had opted in at that moment: the submission's images (photos, PDF pages, ink renders
-- and the raw strokes) are then kept 12 months from upload instead of 30 days (retention.py). Cleared on withdrawal.
ALTER TABLE tx_submissions ADD COLUMN keep_images INTEGER NOT NULL DEFAULT 0;
