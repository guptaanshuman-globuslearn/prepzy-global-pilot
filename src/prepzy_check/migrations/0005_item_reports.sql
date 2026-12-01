-- v0.17: "Report a problem" on every question, see reports.py.
-- item_reports is student data (erasure.py COVERAGE, export, retention.py). item_status and item_audit
-- deliberately have NO student column: the audit trail survives account erasure and names no student.
CREATE TABLE IF NOT EXISTS item_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, cartridge TEXT NOT NULL,
  item_id TEXT NOT NULL, reason TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open', created TEXT NOT NULL DEFAULT (datetime('now')),
  resolved_at TEXT, resolution TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS item_reports_open_one ON item_reports(student, cartridge, item_id) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS item_reports_item ON item_reports(cartridge, item_id, status);
CREATE INDEX IF NOT EXISTS item_reports_student ON item_reports(student, created);
CREATE TABLE IF NOT EXISTS item_status (
  cartridge TEXT NOT NULL, item_id TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'live',
  reason TEXT NOT NULL DEFAULT '', updated TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (cartridge, item_id));
CREATE TABLE IF NOT EXISTS item_audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cartridge TEXT NOT NULL, item_id TEXT NOT NULL,
  action TEXT NOT NULL, actor TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS item_audit_item ON item_audit(cartridge, item_id, id);
