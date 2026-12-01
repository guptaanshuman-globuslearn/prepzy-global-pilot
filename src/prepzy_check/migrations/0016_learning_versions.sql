-- v0.22.1 learning-engine phase 1b (docs/learning-engine/01_CURRENT_ARCHITECTURE.md, finding E10): every attempt
-- and served event records exactly what was answered and under which rules, so a later content correction or
-- rule change never silently rewrites the evidence behind a diagnosis or a mastery decision.
--   item_version     SHA-256 of the served question as students saw it (cms_common.content_hash)
--   template_family  the generator family ('lin2', 'pct', ...) or 'hand:<id>' for a hand-written item
--   rule_version     learning.RULES_VERSION (evidence, corroboration and mastery rules in force)
-- Student data: same table, already covered by erasure.py, the export and retention.py.
ALTER TABLE learning_events ADD COLUMN item_version TEXT;
ALTER TABLE learning_events ADD COLUMN template_family TEXT;
ALTER TABLE learning_events ADD COLUMN rule_version TEXT;
