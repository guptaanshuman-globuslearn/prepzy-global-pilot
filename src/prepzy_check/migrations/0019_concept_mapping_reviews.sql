-- v0.22.1 Round 2: subject-matter-expert sign-off for cross-exam concept mappings. intelligence._MAP says which
-- exam skill tests which exam-independent concept; evidence is pooled or borrowed across exams ONLY through
-- mappings a staff reviewer approved for exactly that concept. Append-only: the latest decision for a mapping
-- wins, and a decision made for a different concept (the map changed since) does not count.
-- Staff data, no student column (erasure.NOT_STUDENT_DATA); kept with the CMS audit trail.
CREATE TABLE IF NOT EXISTS concept_mapping_reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  mapping TEXT NOT NULL,            -- "<cartridge>:<skill>"
  concept TEXT NOT NULL,            -- the concept it was reviewed against
  decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
  reviewer TEXT NOT NULL,           -- staff id
  note TEXT,
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS concept_mapping_reviews_mapping ON concept_mapping_reviews (mapping, id);
