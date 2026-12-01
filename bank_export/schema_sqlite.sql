-- Question bank tables, SQLite (tests, local). Idempotent. Files remain the source of truth (docs/QUESTION_BANK_DATABASE.md).
-- JSON columns are TEXT holding canonical JSON.
CREATE TABLE IF NOT EXISTS bank_meta (
  k TEXT PRIMARY KEY,
  v TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bank_cartridge (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  exam TEXT NOT NULL,
  version TEXT NOT NULL,
  source_note TEXT NOT NULL DEFAULT '',
  manifest_json TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bank_skill (
  cartridge TEXT NOT NULL,
  skill TEXT NOT NULL,
  name TEXT NOT NULL,
  content_area TEXT NOT NULL,
  PRIMARY KEY (cartridge, skill)
);

CREATE TABLE IF NOT EXISTS bank_item (
  uid TEXT NOT NULL,
  id TEXT NOT NULL,
  cartridge TEXT NOT NULL,
  skill TEXT,
  content_area TEXT,
  difficulty TEXT,
  difficulty_original TEXT,
  item_json TEXT NOT NULL,
  serve_status TEXT NOT NULL CHECK (serve_status IN ('served', 'withheld')),
  serve_reason TEXT,
  tier TEXT,
  retired INTEGER NOT NULL DEFAULT 0,
  retired_reason TEXT,
  content_hash TEXT NOT NULL,
  version TEXT NOT NULL,
  source TEXT NOT NULL,
  line INTEGER NOT NULL,
  seq INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (cartridge, uid)
);
CREATE INDEX IF NOT EXISTS ix_bank_item_fetch ON bank_item (cartridge, skill, difficulty, serve_status);
CREATE INDEX IF NOT EXISTS ix_bank_item_id ON bank_item (cartridge, id);

CREATE TABLE IF NOT EXISTS bank_decision (
  cartridge TEXT NOT NULL,
  id TEXT NOT NULL,
  seq INTEGER NOT NULL,
  decision TEXT,
  reviewer TEXT,
  decided_at TEXT,
  decision_json TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  PRIMARY KEY (cartridge, id, seq)
);
