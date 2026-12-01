-- Round 5 completion (Part 0 item 4): the server is the single source of truth for where a student is in first-use
-- setup. One row per student: stage 'diag' (baseline started, the free-or-pass step still ahead) or 'done'. It is only
-- ever moved forward. It replaces the browser-only `pz_onb_<id>` flag; no free text, no identifier beyond the student id.
-- Erasure (DELETE), export, and retention (kept while the account lives) cover it; tests/test_guardian_gates.py.
CREATE TABLE IF NOT EXISTS onboarding_state (
  student TEXT PRIMARY KEY, stage TEXT NOT NULL CHECK (stage IN ('diag','done')),
  updated TEXT NOT NULL DEFAULT (datetime('now')));
