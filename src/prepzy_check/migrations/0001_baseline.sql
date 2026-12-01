-- 0001 baseline: the schema that db.py created before the migration runner existed (v0.15).
-- Portable SQL: written in the SQLite dialect and translated for PostgreSQL by sqlcompat.py
-- (INTEGER -> BIGINT, REAL -> DOUBLE PRECISION, AUTOINCREMENT -> BIGSERIAL, datetime('now') -> UTC text).
-- Every statement is IF NOT EXISTS so applying it to a database that already has the v0.15
-- tables records the baseline without changing them. Timestamps are UTC TEXT
-- ('YYYY-MM-DD HH:MM:SS') on both engines, so comparisons behave identically.
CREATE TABLE IF NOT EXISTS item_stats (
  item_id TEXT PRIMARY KEY, cartridge TEXT NOT NULL, b REAL NOT NULL,
  n INTEGER NOT NULL DEFAULT 0, correct INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS ability (
  student TEXT NOT NULL, scope TEXT NOT NULL, theta REAL NOT NULL, n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (student, scope));
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, session TEXT, cartridge TEXT,
  item_id TEXT NOT NULL, skill TEXT, correct INTEGER NOT NULL, response TEXT,
  misconception TEXT, seconds REAL, at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS attempts_student ON attempts(student, at);
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, mode TEXT NOT NULL,
  length INTEGER NOT NULL, time_limit REAL, skill TEXT, items TEXT NOT NULL DEFAULT '[]',
  current TEXT, started TEXT NOT NULL DEFAULT (datetime('now')), finished TEXT);
-- A targeted mistake session is tied to one generated, verified twin. Keeping the
-- misconception on the session lets us measure whether the student can transfer the fix.
CREATE TABLE IF NOT EXISTS targeted_mistake_sessions (
  session TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL,
  misconception TEXT, twin_id TEXT NOT NULL, created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS mistake_progress (
  student TEXT NOT NULL, cartridge TEXT NOT NULL, misconception TEXT NOT NULL,
  stage TEXT NOT NULL DEFAULT 'new', successful_twins INTEGER NOT NULL DEFAULT 0,
  issued_twins INTEGER NOT NULL DEFAULT 0, last_success_at TEXT, review_due TEXT,
  mastered_at TEXT, updated TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (student, cartridge, misconception));
CREATE TABLE IF NOT EXISTS accounts (
  id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL, name TEXT,
  country TEXT, exam TEXT, exam_date TEXT, guardian_email TEXT, birth_year INTEGER,
  guardian_consent_at TEXT, token_version INTEGER NOT NULL DEFAULT 0,
  email_verified_at TEXT,   -- set by verification.py (v0.15)
  created TEXT NOT NULL DEFAULT (datetime('now')));
-- Auth lifecycle (accounts.py): one row per signed-in device; revoking it kills its access
-- tokens at once. `token_version` on the account kills all of them (password change).
CREATE TABLE IF NOT EXISTS auth_sessions (
  sid TEXT PRIMARY KEY, student TEXT NOT NULL, created INTEGER NOT NULL,
  expires INTEGER NOT NULL, revoked_at INTEGER);
CREATE INDEX IF NOT EXISTS auth_sessions_student ON auth_sessions(student);
CREATE TABLE IF NOT EXISTS refresh_tokens (
  hash TEXT PRIMARY KEY, sid TEXT NOT NULL, student TEXT NOT NULL,
  expires INTEGER NOT NULL, used_at INTEGER);
CREATE INDEX IF NOT EXISTS refresh_tokens_sid ON refresh_tokens(sid);
-- Failed-attempt log for rate limiting; keys are hashes, never emails or raw addresses.
CREATE TABLE IF NOT EXISTS auth_throttle (key TEXT NOT NULL, at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS auth_throttle_key ON auth_throttle(key, at);
-- Password reset links (accounts.py): signed, expiring, single-use; `student` is '' for an address
-- with no account (same work is done so timing does not reveal which emails are registered).
CREATE TABLE IF NOT EXISTS password_resets (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL,
  used_at INTEGER);
CREATE INDEX IF NOT EXISTS password_resets_student ON password_resets(student);
-- Guardian consent (guardian.py). A request is a signed single-use link sent to the guardian; a
-- consent row is the evidence (when, which text, keyed hash of the guardian's IP and email).
CREATE TABLE IF NOT EXISTS guardian_requests (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, guardian_email TEXT NOT NULL,
  created INTEGER NOT NULL, expires INTEGER NOT NULL, used_at INTEGER, outcome TEXT);
CREATE INDEX IF NOT EXISTS guardian_requests_student ON guardian_requests(student);
CREATE TABLE IF NOT EXISTS guardian_consents (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, request_id TEXT NOT NULL,
  guardian_email_hash TEXT NOT NULL, guardian_name TEXT, confirmed_at TEXT NOT NULL,
  ip_hash TEXT NOT NULL, text_version TEXT NOT NULL, text_sha256 TEXT NOT NULL,
  revoked_at TEXT, revoked_by TEXT);
CREATE INDEX IF NOT EXISTS guardian_consents_student ON guardian_consents(student);
-- Single sign-on (sso.py). States hold a one-time nonce and PKCE verifier (no personal data, 10
-- minutes); identities link a provider's stable subject id to an account; exchanges are the
-- one-time codes that hand a finished sign-in to the browser without putting tokens in a URL.
CREATE TABLE IF NOT EXISTS sso_states (
  state_hash TEXT PRIMARY KEY, provider TEXT NOT NULL, nonce TEXT NOT NULL, verifier TEXT NOT NULL,
  binder_hash TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, used_at INTEGER);
CREATE TABLE IF NOT EXISTS sso_identities (
  provider TEXT NOT NULL, sub TEXT NOT NULL, student TEXT NOT NULL, email TEXT,
  created TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (provider, sub));
CREATE INDEX IF NOT EXISTS sso_identities_student ON sso_identities(student);
CREATE TABLE IF NOT EXISTS sso_exchanges (
  code_hash TEXT PRIMARY KEY, student TEXT NOT NULL, is_new INTEGER NOT NULL DEFAULT 0,
  created INTEGER NOT NULL, expires INTEGER NOT NULL, used_at INTEGER);
CREATE TABLE IF NOT EXISTS subscriptions (
  student TEXT PRIMARY KEY, plan TEXT NOT NULL, status TEXT NOT NULL, provider TEXT,
  provider_ref TEXT, current_period_end TEXT, updated TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS payment_events (
  provider TEXT NOT NULL, event_id TEXT NOT NULL, type TEXT, at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (provider, event_id));
CREATE TABLE IF NOT EXISTS usage (
  student TEXT NOT NULL, kind TEXT NOT NULL, day TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (student, kind, day));
CREATE TABLE IF NOT EXISTS checkouts (
  ref TEXT PRIMARY KEY, student TEXT NOT NULL, plan TEXT NOT NULL, provider TEXT NOT NULL,
  currency TEXT NOT NULL, amount INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'created',
  created TEXT NOT NULL DEFAULT (datetime('now')),
  provider_payment TEXT, period_start TEXT, period_end TEXT);   -- added columns: see migration below
CREATE TABLE IF NOT EXISTS tutor_threads (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, attempt_id INTEGER NOT NULL,
  payload TEXT NOT NULL, history TEXT NOT NULL DEFAULT '[]',
  guard_status TEXT, created TEXT NOT NULL DEFAULT (datetime('now')),
  updated TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS tutor_threads_student ON tutor_threads(student, updated);
CREATE TABLE IF NOT EXISTS llm_usage (
  id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, thread_id TEXT,
  feature TEXT NOT NULL, provider TEXT, model TEXT,
  input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0,
  total_tokens INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS llm_usage_student ON llm_usage(student, created);
CREATE TABLE IF NOT EXISTS photo_check_previews (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL,
  question_id TEXT, question_text TEXT, lines_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'ready', result_json TEXT,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS photo_preview_student ON photo_check_previews(student, created);
CREATE TABLE IF NOT EXISTS request_latency (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feature TEXT NOT NULL,
  duration_ms REAL NOT NULL, status INTEGER NOT NULL,
  created TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS request_latency_created ON request_latency(created);
CREATE INDEX IF NOT EXISTS checkouts_payment ON checkouts(provider, provider_payment);
