-- 1 Dec 2026 (owner request): "Request a demo" on the marketing home page (demo_requests.py). No student column: a visitor
-- has no account. Holds what the visitor typed (name, email, exam, role, optional message up to 500 characters), the
-- consent-line version, a keyed hash of the network address (never the address; used for the rate limit) and whether staff
-- have contacted them. retention.py deletes rows after DEMO_REQUEST_DAYS; DemoRequests.erase_email deletes by email on
-- request, and erasure.erase_student deletes the rows for an erased account's email. erasure.py lists it as not student data.
CREATE TABLE IF NOT EXISTS demo_requests (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, exam TEXT NOT NULL, role TEXT NOT NULL, message TEXT,
  consent_version TEXT NOT NULL, ip_key TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new', contacted_at TEXT,
  contacted_by TEXT, created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS demo_requests_email ON demo_requests (email, created);
CREATE INDEX IF NOT EXISTS demo_requests_ip ON demo_requests (ip_key, created);
