-- Question bank tables, MySQL 8 / MariaDB 10.5+ (utf8mb4). Idempotent. Files remain the source of truth (docs/QUESTION_BANK_DATABASE.md).
-- JSON columns are LONGTEXT holding canonical JSON (keeps the exact bytes the content hash was computed from).
CREATE TABLE IF NOT EXISTS bank_meta (
  k VARCHAR(100) NOT NULL PRIMARY KEY,
  v TEXT NOT NULL
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS bank_cartridge (
  id VARCHAR(100) NOT NULL PRIMARY KEY,
  name VARCHAR(255) NOT NULL,
  exam VARCHAR(100) NOT NULL,
  version VARCHAR(100) NOT NULL,
  source_note TEXT NOT NULL,
  manifest_json LONGTEXT NOT NULL,
  content_hash CHAR(64) NOT NULL,
  updated_at DATETIME NOT NULL
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS bank_skill (
  cartridge VARCHAR(100) NOT NULL,
  skill VARCHAR(100) NOT NULL,
  name VARCHAR(255) NOT NULL,
  content_area VARCHAR(100) NOT NULL,
  PRIMARY KEY (cartridge, skill)
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS bank_item (
  uid VARCHAR(190) NOT NULL,
  id VARCHAR(190) NOT NULL,
  cartridge VARCHAR(100) NOT NULL,
  skill VARCHAR(100),
  content_area VARCHAR(100),
  difficulty VARCHAR(40),
  difficulty_original VARCHAR(40),
  item_json LONGTEXT NOT NULL,
  serve_status VARCHAR(10) NOT NULL,
  serve_reason TEXT,
  tier VARCHAR(40),
  retired TINYINT NOT NULL DEFAULT 0,
  retired_reason VARCHAR(100),
  content_hash CHAR(64) NOT NULL,
  version VARCHAR(100) NOT NULL,
  source VARCHAR(255) NOT NULL,
  line INT NOT NULL,
  seq INT NOT NULL,
  updated_at DATETIME NOT NULL,
  PRIMARY KEY (cartridge, uid),
  KEY ix_bank_item_fetch (cartridge, skill, difficulty, serve_status),
  KEY ix_bank_item_id (cartridge, id)
) DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS bank_decision (
  cartridge VARCHAR(100) NOT NULL,
  id VARCHAR(190) NOT NULL,
  seq INT NOT NULL,
  decision VARCHAR(40),
  reviewer VARCHAR(255),
  decided_at VARCHAR(40),
  decision_json LONGTEXT NOT NULL,
  content_hash CHAR(64) NOT NULL,
  PRIMARY KEY (cartridge, id, seq)
) DEFAULT CHARSET=utf8mb4;
