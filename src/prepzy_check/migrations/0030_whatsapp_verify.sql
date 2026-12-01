-- WhatsApp phone verification (whatsapp_otp.py, docs/WHATSAPP_VERIFICATION.md).
-- phone_otps: one row per code sent. The code itself is never stored: `code_hash` is a salted HMAC-SHA256 (per-row
-- salt, key derived from PREPZY_AUTH_SECRET). `phone_hash` and `ip_hash` are keyed HMAC pseudonyms (the raw number
-- and address are not stored); `phone_masked` is the display form (+91*******210). The rows are also the counters
-- for the resend cooldown and the daily caps (per number, per address, per account). status is 'sent' or 'failed'
-- (the provider refused it; failed rows cost the student nothing). Student data: keyed on `student`, so erasure
-- deletes it and the export lists it (without hashes or salts, erasure.EXPORT_REDACT); retention.py deletes rows
-- 2 days after they were sent (the longest limit window is 24 hours).
CREATE TABLE IF NOT EXISTS phone_otps (
  id TEXT PRIMARY KEY, student TEXT NOT NULL, phone_hash TEXT NOT NULL, phone_masked TEXT NOT NULL,
  ip_hash TEXT NOT NULL, salt TEXT NOT NULL, code_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'sent' CHECK (status IN ('sent','failed')),
  created INTEGER NOT NULL, expires INTEGER NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, consumed_at INTEGER);
CREATE INDEX IF NOT EXISTS phone_otps_student ON phone_otps (student, created);
CREATE INDEX IF NOT EXISTS phone_otps_phone ON phone_otps (phone_hash, created);
CREATE INDEX IF NOT EXISTS phone_otps_ip ON phone_otps (ip_hash, created);
-- The verified number on the account: an HMAC pseudonym (one verified account per number), the masked display value
-- and when it was verified. Email stays the identity; the full number is never kept. Erasure deletes the account row.
ALTER TABLE accounts ADD COLUMN phone_hash TEXT;
ALTER TABLE accounts ADD COLUMN phone_masked TEXT;
ALTER TABLE accounts ADD COLUMN phone_verified_at TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS accounts_phone_hash ON accounts (phone_hash) WHERE phone_hash IS NOT NULL;
