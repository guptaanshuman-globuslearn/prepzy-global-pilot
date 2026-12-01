-- v0.19 phase 2: AI configuration from the CMS (docs/48 section 9, ai_routing.py). No student data in any
-- table here: rows name features, providers, model ids, cartridges and staff ids. API keys are never stored;
-- they stay in environment variables. The configuration version lives in cms_meta (key ai_config_version),
-- so every app process reloads within about five seconds of a change.

-- One row per feature that the CMS has configured (no row: the environment decides, PREPZY_LLM*).
-- provider: anthropic | openai | browser | off. params_json: {temperature?, max_tokens?, voice?, language?}.
CREATE TABLE IF NOT EXISTS ai_feature_config (
  feature TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL DEFAULT '',
  params_json TEXT NOT NULL DEFAULT '{}', enabled INTEGER NOT NULL DEFAULT 1,
  version INTEGER NOT NULL DEFAULT 1,
  updated TEXT NOT NULL DEFAULT (datetime('now')), updated_by TEXT NOT NULL DEFAULT '');
-- Every saved version of a feature row, newest version last (append only).
CREATE TABLE IF NOT EXISTS ai_feature_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feature TEXT NOT NULL, version INTEGER NOT NULL,
  provider TEXT NOT NULL, model TEXT NOT NULL DEFAULT '', params_json TEXT NOT NULL DEFAULT '{}',
  enabled INTEGER NOT NULL DEFAULT 1, changed_by TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS ai_feature_history_feature ON ai_feature_history(feature, version);

-- Question generation routes: (cartridge | *, content_area | *, skill | *). The most specific match wins
-- (skill > content_area > cartridge). Replaced as a whole by PUT /v1/cms/ai/generation-routes.
CREATE TABLE IF NOT EXISTS ai_generation_routes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cartridge TEXT NOT NULL, content_area TEXT NOT NULL DEFAULT '*',
  skill TEXT NOT NULL DEFAULT '*', provider TEXT NOT NULL, model TEXT NOT NULL DEFAULT '',
  params_json TEXT NOT NULL DEFAULT '{}', enabled INTEGER NOT NULL DEFAULT 1,
  max_items_per_run INTEGER NOT NULL DEFAULT 10, daily_item_cap INTEGER NOT NULL DEFAULT 50,
  updated TEXT NOT NULL DEFAULT (datetime('now')), updated_by TEXT NOT NULL DEFAULT '',
  UNIQUE (cartridge, content_area, skill));

-- One row per generation run. route_key: "cartridge|content_area|skill" of the route that decided it
-- ("default" when none matched); day (UTC) and route_key carry the daily item cap.
-- status: running | done | failed | refused. cost_micro_usd: what the model call cost (ai_cost.py).
CREATE TABLE IF NOT EXISTS ai_generation_jobs (
  id TEXT PRIMARY KEY, cartridge TEXT NOT NULL, content_area TEXT NOT NULL DEFAULT '',
  skill TEXT NOT NULL DEFAULT '', route_key TEXT NOT NULL DEFAULT 'default', provider TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '', requested INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL DEFAULT 0,
  rejected INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'running', staff_id TEXT NOT NULL DEFAULT '',
  day TEXT NOT NULL DEFAULT '', at TEXT NOT NULL DEFAULT (datetime('now')),
  cost_micro_usd INTEGER NOT NULL DEFAULT 0, estimated INTEGER NOT NULL DEFAULT 0,
  detail_json TEXT NOT NULL DEFAULT '{}');
CREATE INDEX IF NOT EXISTS ai_generation_jobs_day ON ai_generation_jobs(day, route_key);
CREATE INDEX IF NOT EXISTS ai_generation_jobs_at ON ai_generation_jobs(at);
