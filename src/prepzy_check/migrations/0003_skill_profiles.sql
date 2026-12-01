-- 0003 skill profiles in the database (skill_profile.DbProfileStore).
-- `key` is an HMAC of the student id, never the id itself; `data` is the profile JSON (skills, misconception
-- counts, last 200 check summaries without working text). Keeping profiles here means they are covered by the
-- same backups, point-in-time recovery and encryption at rest as everything else, and any number of app
-- containers can share them (the file store needs a shared disk and is single-writer).
CREATE TABLE IF NOT EXISTS skill_profiles (
  key TEXT PRIMARY KEY, data TEXT NOT NULL, updated TEXT NOT NULL DEFAULT (datetime('now')));
