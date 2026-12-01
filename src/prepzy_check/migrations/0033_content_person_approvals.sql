-- A person's approval of a question whose key code could not prove (CMS admin override, owner decision 20 Nov 2026).
-- Freeze brief T1: written to the database instead of cartridges/<id>/review/decisions.jsonl, so it survives a redeploy
-- and every server instance sees it. Staff data (no student data). The CMS serve check reads this table and, for
-- older approvals, the file.
CREATE TABLE IF NOT EXISTS content_person_approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cartridge TEXT NOT NULL, item_id TEXT NOT NULL, reviewer TEXT NOT NULL,
  staff_id TEXT NOT NULL, method TEXT NOT NULL DEFAULT 'cms_admin_override', at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS content_person_approvals_item ON content_person_approvals (cartridge, item_id);
