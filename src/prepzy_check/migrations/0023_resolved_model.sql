-- Round 4 brief section 0 (Models): where only an undated alias exists (for example gpt-6-luna), every response's
-- own model id is recorded, so a silent change behind the alias is visible and fails the release check
-- (release_audit.model_id_drift, docs/06).
--   llm_usage.resolved_model   the model id the provider's response named for this call (NULL = not reported)
--   ai_spend.resolved_models   comma list of every id the responses named for that day x feature x provider x model
--                              (no student column: survives erasure, which the release check needs)
ALTER TABLE llm_usage ADD COLUMN resolved_model TEXT;
ALTER TABLE ai_spend ADD COLUMN resolved_models TEXT;
