-- Round 4 Session 4.6 (docs/48 section 11): CMS control plane.
--   cms_change_requests       the two-person rule for retire / restore (and any later kind registered in
--                             cms_control.KINDS): one staff or automation identity requests, a DIFFERENT human decides.
--                             No student column (item ids and staff ids only).
--   student_limit_overrides   a per-student daily limit for one usage kind, with a reason and an expiry (brief 4.6d).
--                             Student keyed: erasure.py deletes it, the export includes it, retention.py purges
--                             expired rows. Staff ids and a reason only; no other student data.
CREATE TABLE IF NOT EXISTS cms_change_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, cartridge TEXT NOT NULL DEFAULT '',
  payload TEXT NOT NULL DEFAULT '{}', reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  requested_by TEXT NOT NULL, requested_at TEXT NOT NULL DEFAULT (datetime('now')),
  decided_by TEXT, decided_at TEXT, decision_note TEXT, result TEXT);
CREATE INDEX IF NOT EXISTS cms_change_requests_status ON cms_change_requests(status, id);
CREATE TABLE IF NOT EXISTS student_limit_overrides (
  student TEXT NOT NULL, kind TEXT NOT NULL, daily_limit INTEGER NOT NULL, reason TEXT NOT NULL,
  expires TEXT NOT NULL, created_by TEXT NOT NULL, created TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (student, kind));
CREATE INDEX IF NOT EXISTS student_limit_overrides_expires ON student_limit_overrides(expires);
