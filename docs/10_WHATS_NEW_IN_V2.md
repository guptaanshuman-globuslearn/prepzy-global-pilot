# 10 · What is new in v2

> Historical record (v2 (0.2), 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

v2 turns the SAT/GRE reference into an MVP for **SAT Math, ACT Math, GRE Quant, GMAT Quant and
GMAT Data Sufficiency**, adds the pieces that make it defensible, and fixes three bugs the new
benchmark found in code inherited from v1.

## New modules

| Module | What it does |
|---|---|
| `misconceptions.py` | The mistake library: 14 misconceptions with error type, stage, explanation, corrected step and remediation drill. Every flagged mistake is logged against one. |
| `templates.py` | 14 parameterised templates across 5 cartridges. Each emits a verified item (key computed by code), traps from the mistake library, and labelled clean / shortcut / flawed cases. |
| `offbank.py` | Questions not in the bank: a rule extractor (or your LLM) proposes givens; code checks that no number is invented, that SymPy gives exactly one value, that exactly one choice matches, and that the skill exists. Otherwise it abstains. |
| `ds.py` | GMAT Data Sufficiency decided by SymPy: key, explanation and the reason behind each wrong letter. |
| `speed.py` | Coaching against each exam's pace (SAT 95 s, ACT 67 s, GRE 104 s, GMAT 129 s per question). |
| `skill_profile.py` | BKT mastery per skill, mistake notebook, mistakes per stage, HMAC-keyed storage, token access control, erasure. |
| `stats.py` | Clopper-Pearson bounds, cases needed for a target, threshold calibration from labelled data. |
| `benchmark.py` | The brief's metrics per cartridge × area × slice (bank / off-bank), with bounds and ship gates. |
| `provenance.py` | Originality gate for adapted questions; blocks recalled live items. |
| `tools.py` | `generate`, `benchmark`, `provenance` commands. |
| `whitelabel/` | Multi-tenant Verified Step-Check API (docs/12). |
| `doubt_solver_app/handoff_adapter.py`, `solution_guard.py` | The doubt solver accepts the check handoff and never shows or caches an unverified solution. |

New cartridges: `act_math` (enhanced ACT, 4 choices), `gmat_quant` (problem solving, arithmetic
and algebra, no geometry), `gmat_di` (value-type Data Sufficiency). Each has hand-written items
plus `generated/seed7.jsonl` from the templates.

## Changes to existing code

| File | Change |
|---|---|
| `checker.py` | Off-bank resolver hook; search matches must have the same numbers, relations and choices; unmatched questions give the engine only extracted equations, never prose; a known trap that precedes a proof (and is not true at the key) is shown as the location; misconception and coaching on every result. |
| `cartridge.py` | `generated/*.jsonl` loading, exact-text lookup before fuzzy search, `data_sufficiency` format, trap `misconception` field, `item_to_question` / `with_questions`. |
| `api.py` | Off-bank on by default, `seconds_spent`, profile endpoints with tokens, misconception drills. |
| `result.py`, `handoff.py` | `misconception`, `coaching`, `profile` fields; handoff carries the misconception. |
| `web/index.html` | Shows speed coaching and the mistake pattern. |
| `doubt_solver_app/main.py` | `POST /doubt-solver/v3/from-check`; exam solutions verified before use or caching. |
| `doubt_solver_app/workflow/graph.py` | Persistent checkpointer via `DOUBT_SOLVER_CHECKPOINT_DB`. |

`src/engine/` is unchanged.

## Bugs the benchmark found (all fixed, all with regression tests)

1. **Wrong answer key from fuzzy search (inherited).** "If 9x + 7 = 106" matched the bank's
   "If 4x − 7 = 2x + 9" on the shared tokens 7, 9 and x, so the student was checked against the
   wrong key. Then "3x + 2 = 11" matched "2x − 3 < 11" (same numbers, different order and
   relation). Fix: a match must have the same numbers in the same order, the same relation
   symbols and, if typed, the same choices.
2. **Prose read by the engine (inherited).** For unmatched questions the engine's school-maths
   prose reader "proved" correct first lines wrong. Off-bank false alarms were 20–78% per area.
   Fix: the engine sees only equations cut out of the question (`math_runs`).
3. **Proof in the wrong place (v1 decision table).** A setup error made with true arithmetic
   ("4 × 12 = 48" when there are 5 numbers) was not flagged, but the later consequence was
   proven, so the location was wrong. Fix: an earlier known-trap line wins, with the proof as
   its evidence, unless that line holds at the answer's own values.

Before the fixes, off-bank checks would have accused correct students in up to 3 of 4 cases in
some areas. After: zero false alarms and zero wrong verdicts in every area (FINDINGS.md).
