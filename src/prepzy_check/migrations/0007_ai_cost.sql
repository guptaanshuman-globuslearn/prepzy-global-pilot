-- v0.18 AI cost control (ai_cost.py): metered usage, token budgets, global spend caps, alerts.
-- llm_usage stays the per-call, per-student ledger (erasure.py DELETE, export, retention LLM_USAGE_DAYS).
-- Rows written before this migration are labelled status='legacy': their tokens (if any) were not priced.
--   status: reserved (claimed before the call, counts against budgets and caps) | metered (provider token
--   counts) | estimated (provider reported none; tokens estimated, estimated=1) | legacy
--   cost_micro_usd: computed by code from the price table; NULL = no price known (development only)
ALTER TABLE llm_usage ADD COLUMN status TEXT NOT NULL DEFAULT 'legacy';
ALTER TABLE llm_usage ADD COLUMN estimated INTEGER NOT NULL DEFAULT 0;
ALTER TABLE llm_usage ADD COLUMN cost_micro_usd INTEGER;
ALTER TABLE llm_usage ADD COLUMN reserved_tokens INTEGER NOT NULL DEFAULT 0;
ALTER TABLE llm_usage ADD COLUMN reserved_micro_usd INTEGER NOT NULL DEFAULT 0;
CREATE INDEX IF NOT EXISTS llm_usage_status ON llm_usage(status, created);
CREATE INDEX IF NOT EXISTS llm_usage_created ON llm_usage(created);
-- ai_spend and ai_cost_alerts have NO student column by design: global aggregates that survive erasure.
CREATE TABLE IF NOT EXISTS ai_spend (
  day TEXT NOT NULL, feature TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
  calls INTEGER NOT NULL DEFAULT 0, input_tokens INTEGER NOT NULL DEFAULT 0,
  output_tokens INTEGER NOT NULL DEFAULT 0, cost_micro_usd INTEGER NOT NULL DEFAULT 0,
  estimated_calls INTEGER NOT NULL DEFAULT 0, unpriced_calls INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, feature, provider, model));
CREATE TABLE IF NOT EXISTS ai_cost_alerts (
  period TEXT NOT NULL, level TEXT NOT NULL, spent_micro_usd INTEGER NOT NULL DEFAULT 0,
  cap_micro_usd INTEGER NOT NULL DEFAULT 0, sent_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (period, level));
