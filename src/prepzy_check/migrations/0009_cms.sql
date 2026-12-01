-- v0.19: content management system (docs/48_CMS.md). No student data in any table here: staff are
-- employees or contractors, items are content. Student reports stay in item_reports (0005) and are only
-- read by the CMS. Sections are owned by modules: staff (cms_auth.py), content (cms_content.py),
-- allocation (cms_allocation.py). Staff-linked rows are kept for audit; see retention.py for sessions.

-- ---------------------------------------------------------------- staff (cms_auth.py)
CREATE TABLE IF NOT EXISTS staff_users (
  id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '',
  pw_hash TEXT NOT NULL, role TEXT NOT NULL, exams TEXT NOT NULL DEFAULT '[]',
  totp_secret TEXT, totp_enabled INTEGER NOT NULL DEFAULT 0, totp_last_step INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, must_change_password INTEGER NOT NULL DEFAULT 1,
  created TEXT NOT NULL DEFAULT (datetime('now')), created_by TEXT, last_login TEXT);
-- stage: enroll | totp (password accepted, 10 min) | full. Times are epoch seconds.
CREATE TABLE IF NOT EXISTS staff_sessions (
  sid_hash TEXT PRIMARY KEY, staff_id TEXT NOT NULL, stage TEXT NOT NULL DEFAULT 'full',
  created INTEGER NOT NULL, expires INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  revoked INTEGER NOT NULL DEFAULT 0, revoked_at INTEGER);
CREATE INDEX IF NOT EXISTS staff_sessions_staff ON staff_sessions(staff_id, expires);
CREATE INDEX IF NOT EXISTS staff_sessions_expires ON staff_sessions(expires);
-- Lockout log: key is 'e:'+sha256(email) or 'i:'+sha256(client ip); purged after a day (retention.py).
CREATE TABLE IF NOT EXISTS staff_login_failures (
  key TEXT NOT NULL, at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS staff_login_failures_key ON staff_login_failures(key, at);
CREATE INDEX IF NOT EXISTS staff_login_failures_at ON staff_login_failures(at);
CREATE TABLE IF NOT EXISTS cms_audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, staff_id TEXT NOT NULL, action TEXT NOT NULL,
  cartridge TEXT NOT NULL DEFAULT '', item_id TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS cms_audit_at ON cms_audit(at);
CREATE INDEX IF NOT EXISTS cms_audit_item ON cms_audit(cartridge, item_id, id);
CREATE INDEX IF NOT EXISTS cms_audit_staff ON cms_audit(staff_id, id);

-- ---------------------------------------------------------------- content (cms_content.py)
-- One row per proposed version of an item. item_json is the full cartridge item (docs/03 fields).
-- state: draft | in_review | changes_requested | reviewed | published | rejected | withdrawn | superseded
-- base_hash/base_json: content_hash and item of the live version the author started from ('' for a new
-- item); approval answers 409 when the live hash differs. warnings_ack: the reviewer acknowledged the
-- validation warnings when passing it. author/reviewer/approver are staff ids (two-person rule).
CREATE TABLE IF NOT EXISTS content_revisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cartridge TEXT NOT NULL, item_id TEXT NOT NULL,
  is_new INTEGER NOT NULL DEFAULT 0, base_hash TEXT NOT NULL DEFAULT '', base_json TEXT NOT NULL DEFAULT '',
  item_json TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'draft', author TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
  validation_json TEXT NOT NULL DEFAULT '{}', warnings_ack INTEGER NOT NULL DEFAULT 0,
  created TEXT NOT NULL DEFAULT (datetime('now')), updated TEXT NOT NULL DEFAULT (datetime('now')),
  submitted_at TEXT, reviewer TEXT, reviewed_at TEXT, approver TEXT, approved_at TEXT, published_at TEXT);
CREATE INDEX IF NOT EXISTS content_revisions_item ON content_revisions(cartridge, item_id, id);
CREATE INDEX IF NOT EXISTS content_revisions_state ON content_revisions(state, cartridge);
CREATE INDEX IF NOT EXISTS content_revisions_author ON content_revisions(author, state);
CREATE INDEX IF NOT EXISTS content_revisions_reviewer ON content_revisions(reviewer, reviewed_at);
CREATE INDEX IF NOT EXISTS content_revisions_approver ON content_revisions(approver, approved_at);
-- The live overlay: the published revision of an item replaces (or adds to) the cartridge file version.
CREATE TABLE IF NOT EXISTS content_published (
  cartridge TEXT NOT NULL, item_id TEXT NOT NULL, revision_id INTEGER NOT NULL, item_json TEXT NOT NULL,
  content_hash TEXT NOT NULL, published_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (cartridge, item_id));
CREATE TABLE IF NOT EXISTS revision_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, revision_id INTEGER NOT NULL, staff_id TEXT NOT NULL,
  body TEXT NOT NULL, at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS revision_comments_rev ON revision_comments(revision_id, id);
-- A person read the live item as it stands (content_hash) and gave a verdict: the human-review sample.
-- verdict: pass | needs_fix | fail
CREATE TABLE IF NOT EXISTS item_reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cartridge TEXT NOT NULL, item_id TEXT NOT NULL,
  content_hash TEXT NOT NULL, reviewer TEXT NOT NULL, verdict TEXT NOT NULL,
  checklist TEXT NOT NULL DEFAULT '{}', notes TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS item_reviews_item ON item_reviews(cartridge, item_id, id);
CREATE INDEX IF NOT EXISTS item_reviews_reviewer ON item_reviews(reviewer, at);
-- content_version (absent = 0): bumped by every publish; each app process re-applies overlays when it changes.
CREATE TABLE IF NOT EXISTS cms_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

-- ---------------------------------------------------------------- allocation (cms_allocation.py)
-- kind: review (read and give a verdict) | fix (make a revision) | write (new item)
-- filter_json is the filter as resolved at creation (including the sampling seed), so a batch can be
-- re-derived. cartridges: JSON list of the cartridge ids its tasks sit in. due: UTC 'YYYY-MM-DD HH:MM:SS'.
CREATE TABLE IF NOT EXISTS review_batches (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, kind TEXT NOT NULL,
  cartridges TEXT NOT NULL DEFAULT '[]', filter_json TEXT NOT NULL DEFAULT '{}',
  strategy TEXT NOT NULL DEFAULT 'unassigned', assignees TEXT NOT NULL DEFAULT '[]',
  created_by TEXT NOT NULL, due TEXT,
  status TEXT NOT NULL DEFAULT 'open', created TEXT NOT NULL DEFAULT (datetime('now')));
-- One task. status: open | in_progress | done | skipped. source: batch | report | review | pull | manual.
-- assignee NULL = unassigned (claimable by anyone with the kind's permission and scope). result_ref: the
-- revision id that closed a fix/write task, or the verdict that closed a review task.
CREATE TABLE IF NOT EXISTS review_assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id INTEGER, cartridge TEXT NOT NULL, item_id TEXT NOT NULL,
  kind TEXT NOT NULL, assignee TEXT, status TEXT NOT NULL DEFAULT 'open', due TEXT,
  source TEXT NOT NULL DEFAULT 'manual', detail TEXT NOT NULL DEFAULT '', result_ref TEXT NOT NULL DEFAULT '',
  created TEXT NOT NULL DEFAULT (datetime('now')), completed_at TEXT);
CREATE INDEX IF NOT EXISTS review_assignments_assignee ON review_assignments(assignee, status);
CREATE INDEX IF NOT EXISTS review_assignments_item ON review_assignments(cartridge, item_id, status);
CREATE INDEX IF NOT EXISTS review_assignments_batch ON review_assignments(batch_id, status);
-- At most one open task per (item, kind).
CREATE UNIQUE INDEX IF NOT EXISTS review_assignments_one_open ON review_assignments(cartridge, item_id, kind)
  WHERE status IN ('open', 'in_progress');
