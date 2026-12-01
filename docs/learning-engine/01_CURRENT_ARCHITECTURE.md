# Learning State and Evidence Audit (Phase 0)

Status: audit of the code as it is, 16 Nov 2026. Branch `feature/content-review-hardening` (commit `22917b8`),
which sits two commits after the brief's baseline `0574a4e` on `feature/math-transcription`. Those two commits
(`4bed56e`, `22917b8`) touch only content review, datasets and the CMS: **none of the learning-engine modules
changed** (`git diff 0574a4e -- learning.py practice.py memory.py app_routes.py api.py skill_profile.py ability.py
concepts.py` is empty), so every finding in the brief's section 3 still applies and was re-verified here.

This is the "required first response" of the Core Learning Engine brief (section 17). **Phase 1a (section 7,
items 1-6) has since been implemented**: see section 9 for what changed and the tests.

## 1. Current flow

```mermaid
flowchart TD
  P[Practice answer<br/>POST /v1/practice/sessions/sid/answer] --> PA[Practice.answer -> grade]
  PA --> R1[Practice.record: tx1 attempts + ability + item_stats]
  R1 --> OB[observer: skill_profile BKT + profile.misconceptions counter<br/>separate write, file or skill_profiles row]
  PA --> MP[legacy mistake_progress upsert, tx2]
  P --> LO[Learning.observe, tx3: learning_events + mistakes]
  P --> AN[analytics.answer, tx4]
  M[Mock: submit-section] --> R2[Practice.record per answer]
  M -->|finished| LO2[Learning.observe for every answered item, one tx each]
  C[Checker POST /v1/check] --> BKT2[skill_profile.observe]
  C --> LO3[Learning.observe source=check, proven if basis proof/known_trap]
  C --> AN2[analytics.answer typed]
  F[Fix my mistakes<br/>/v1/learning/mistakes/mid/next, hint, answer] --> LA[Learning.next_item / hint / attempt]
  LA --> LE[(learning_events + mistakes)]
  F --> AN3[analytics.answer fix]
  T[Targeted practice, mode=targeted<br/>'Beat this' buttons] --> PA
```

## 2. State stores: who writes, who reads

| Store | Written by | Read by (student surface) | Meaning today |
|---|---|---|---|
| `attempts` | `Practice.record` (practice, targeted, mocks); `api.remember` (signed-in bank checks, no session, no ability update) | Memory timeline/patterns, Progress, Learning `_seen`, tutor handoff | One row per practice/mock answer and per bank check. **Not** written by Fix-my-mistakes answers |
| `ability` (theta, n) | `Practice.record` | `concepts.mastery` -> **Skills** screen, "mastered" notifications, adaptive selection | Elo/3PL ability per skill and exam |
| `item_stats` | `Practice.record` | adaptive selection | Item difficulty (b) |
| `skill_profiles` (BKT) + `Profile.misconceptions` | practice observer, checker | `/v1/profile`, checker result `profile`, `impact.at_stake/readiness` (exam readiness) | BKT mastery, uncalibrated defaults; a third misconception counter |
| `learning_events` | `Learning.observe/hint/next_item/attempt` | Fix my mistakes timeline, Memory, north-star metric | Evidence journal (not fully append-only, finding E2) |
| `mistakes` | `Learning` | Fix my mistakes, Today next action, Memory | Misconception state machine (authoritative in the UI) |
| `mistake_progress`, `targeted_mistake_sessions` | `Practice.start(targeted)`, `Practice.answer` | **nothing reads `mistake_progress`** (only its own updater and erasure) | Legacy second mastery machine (1 success -> review +1 day -> mastered) |
| `intelligence.ConceptModel` (computed) | read model over attempts | Progress `/v1/intelligence/concepts`, study planner | Beta posterior per concept; borrows 0.5 weight across exams via a code-defined `SkillGraph` |
| `analytics_events` | `analytics.answer` etc. | admin metrics | Allow-listed product events |

There are therefore **four skill estimates** (ability/Elo, BKT, Beta ConceptModel, concepts' mastery label) and
**three misconception records** (`mistakes`, `mistake_progress`, `Profile.misconceptions`).

## 3. Findings

Severity: P0 = can create false mastery, false diagnosis or lost/duplicated evidence; P1 = inconsistent meaning or
missing measurement; P2 = hygiene.

| # | Finding | Evidence | Sev |
|---|---|---|---|
| E1 | **A failed delayed review or transfer does not reset progress.** A wrong answer that is not the same misconception (another trap, or unclassified) leaves the record at `review_due` / `provisionally_mastered`; the student is served a new item and may keep trying until one is right. Verified: 3 wrong review answers, then 1 right -> `provisionally_mastered`. The documented (1/4)^4 guessing bound does not hold. | `learning.py` attempt(): `UPDATE ... state=CASE WHEN state IN ('detected','diagnosed') ...`; probe script | P0 |
| E2 | `learning_events` is not append-only: every wrong attempt is inserted, then `UPDATE learning_events SET mistake_id=?`. | `learning.py:168` | P0 |
| E3 | Practice evidence is written in four separate transactions (record, profile, legacy progress, `Learning.observe`, analytics). A failure after `record` loses the learning event for good: the retry is refused with "already answered". | `practice.answer`, `app_routes.answer` | P0 |
| E4 | No idempotency key anywhere. Checker retries add a second attempt event, a second occurrence and a second analytics event; remediation answers rely on a check-then-insert (`already answered`) outside the transaction, so two concurrent requests can both count. | `api._learn_from_check`, `Learning.attempt` | P0 |
| E5 | **Two live remediation paths.** The "Beat this" buttons (`web/app.html` 4 call sites) start `mode=targeted` practice. Its answers advance only `mistake_progress`, which nothing displays, while the app tells the student "Your mistake is scheduled for a spaced review before it can be marked mastered". The real record (`mistakes`) is not advanced by these answers (they arrive as ordinary `attempt:practice` evidence). | `practice.py:309-360, 491-558`; `app.html:2171` | P0 (misleading) |
| E6 | Diagnosis corroboration ignores independence: a hinted wrong answer on a remediation twin counts as the "second distinct item" that confirms. Policy is undefined rather than wrong. | `observe()`: `len(items) >= 2` | P1 |
| E7 | North-star recurrence counts a mastered pattern as "met again" when any later attempt hits the same **skill**, even if that item cannot elicit the misconception; patterns never re-tested are not reported separately. | `memory.north_star` | P1 |
| E8 | Four skill estimates with different meanings shown on different screens without labels: Skills uses Elo `ability`; exam readiness uses uncalibrated BKT; Progress uses the Beta ConceptModel; mistakes use the state machine. Remediation answers update none of the Elo/attempts stores and checker verdicts update `attempts` but not Elo `ability`, so fixing a mistake does not move the Skills screen. | `concepts.py`, `impact.py`, `intelligence.py`, `loop_answer` | P1 |
| E9 | Cross-exam pooling (`intelligence.SkillGraph`, BORROW 0.5) uses a code-defined concept map with no SME review record or version. The brief requires approved mappings. | `intelligence.py:173` | P1 |
| E10 | Events carry no item/content version, template family, taxonomy version, rule version or input mode. Template identity is inferred from the item id by regex; hand-written items are "their own template", so any unseen hand-written item of the skill qualifies as **transfer**, even a near-identical one or one that does not test the misconception. | `_template()`, `_choose(transfer)` | P1 |
| E11 | Mock evidence: `Learning.observe` runs once per item only when the whole mock finishes, one transaction per item; mock answers send no `answer_checked` analytics. A failure mid-loop loses the rest. | `finished_mock` | P1 |
| E12 | Pulled/corrected keys stop new remediation (`origin pulled -> None`, pulled templates excluded) but past diagnoses resting on that key are not qualified or flagged. | `_choose`, `reports.pulled_set` | P1 |
| E13 | `Profile.misconceptions` is a third counter, fed by practice only, shown via `/v1/profile` "recurring_mistakes". | `app_routes.observer` | P2 |

What already meets the brief (keep it): one trap match = suspected; same item twice is not corroboration;
proven checker step confirms; unclassified errors name no misconception; independence is decided server-side from
logged hints; two independent fresh twins, a review that cannot unlock early, a transfer from a different template;
recurrence reopens; served-but-unanswered items are re-served (no shopping on the twin step); pulled items and
templates are never served; the twin key and trap are re-checked at runtime; the "no fresh question" case shows the
key idea instead of a dead end; checker "take another look" never confirms; erasure covers `learning_events`,
`mistakes`, `attempts`, `ability`, `mistake_progress`, `targeted_mistake_sessions`.

## 4. Remediation coverage (maths banks, live data)

| Cartridge | Items | Items with a mapped trap | Skill-misconception pairs in the bank | ...with a twin template | Skills with 2+ templates |
|---|---|---|---|---|---|
| sat_math | 2,403 | 1,888 | 41 | 41 | 3 of 16 |
| act_math | 802 | 777 | 39 | 39 | 2 of 9 |
| gre_quant | 1,876 | 1,056 | 19 | 14 | 0 of 18 |
| gmat_quant | 916 | 748 | 11 | 10 | 0 of 7 |

182 misconceptions in the library, 58 templates. Twin supply is good for SAT/ACT; **genuine transfer supply is
thin**: few skills have a second generator, so transfer mostly falls back to any hand-written item of the skill
(E10).

## 5. CMS fields vs the brief's content metadata (section 8.1)

| Brief field | Exists today | Gap |
|---|---|---|
| Exam / section / skill | cartridge, `content_area`, `skill` (validated against the manifest) | no sub-skill; no taxonomy version |
| Misconception/trap mapping | `traps[].answer / error_type / misconception`; `unmapped_trap` warning; English requires mapped traps | no SME-validated flag per mapping |
| Solution structure | `solution[]`, `key_check`, `givens` (`no_machine_key` warning) | no "first-error relevance" per step |
| Difficulty | `difficulty` + measured `item_stats.b` | none |
| Template family | inferred from id | no explicit `template_family`, near/far transfer families |
| Modality / representation | `answer_format`, `task_type`, stimulus | no representation/context tag |
| Hints | misconception `drill` + first solution step | no per-item hint ladder |
| Source / licence | `provenance` (licence, dataset, attribution); v0.22.1 `approval` block | none for imported items |
| Review governance | CMS revisions (author / reviewer / approver), `item_reviews`, auto-review provenance | none |
| Checker support | `key_check`, content-audit codes | no "safe for first-error diagnosis" flag |

## 6. What the v0.22.1 builds already cover

| Brief requirement | Covered by | Status |
|---|---|---|
| Ambiguous transcription asks for confirmation; original work and literal reading kept; no silent correction | transcription reliability round (docs/54) | Done, flag still off in production |
| A checker uncertainty never becomes a wrong verdict | checker + v0.22.1 consensus rules | Done |
| Content provenance, licence, approval path labelled (code vs human) | content-review hardening (docs/58 s4, docs/48 s10) | Done for imported items |
| Wrong-key protection before items reach students | auto-review gates, challenge, re-audit | Done (415 kept of 520) |
| Pulled items never served | existing `reports.pulled_set` | Done |
| Learning-engine ledger, idempotency, diagnosis policy, mastery integrity, metrics | - | **Not started** (this audit) |

## 7. Proposed plan (small, testable steps)

Phase 1 is the only phase to build next; each item is one PR-sized change with tests written first.

**Phase 1a - mastery and evidence integrity (P0)**
1. E1: a wrong review or transfer answer, of any kind, returns the record to `practising` with streak 0 (two fresh
   twins again, then a new review). Test: the probe above must end in `practising`. File: `learning.py`.
2. E2: resolve the mistake row before inserting the attempt event, insert it once with `mistake_id`; remove the
   `UPDATE`. Add a test that no `UPDATE learning_events` statement exists and that replaying events rebuilds
   `mistakes`. File: `learning.py`.
3. E4: `idempotency_key` column + unique index on `learning_events(student, idempotency_key)`; the server derives
   it (practice: session+item; remediation: mistake+item+step; checker: check id; mock: mock+item). A duplicate
   returns the first result. Migration + backfill NULL. Files: `learning.py`, `api.py`, `app_routes.py`,
   migrations.
4. E3/E11: one logical attempt id shared by `attempts`, `learning_events` and analytics; a reconciliation command
   (`tools learning-reconcile`) that finds attempts with no learning event and replays them through
   `Learning.observe` with the same idempotency key. No atomicity claim beyond that.
5. E5: route the "Beat this" buttons to `/v1/learning/mistakes/{id}` (Fix my mistakes); keep `mode=targeted`
   accepted for old clients but stop writing `mistake_progress`; fix the misleading message; keep the tables for
   erasure until a later migration drops them.
6. E6: written policy, enforced in code: a hinted wrong answer may keep a pattern `suspected` but cannot confirm
   it; confirmation needs two distinct items answered independently, or a proven checker step.

**Phase 1b - versions and honest metrics (P1)**
7. E10: add `item_version` (content hash), `template_family`, `rule_version`, `source`, `input_mode` to new
   events; explicit `template_family` on generated items; transfer must come from a different family **and** be
   tagged for the same skill (stored items with a mapped trap for the misconception preferred).
8. E7: north-star counts "met again" only when the later item can elicit the misconception (a trap with that id,
   or a twin/review/transfer for it); report `mastered_not_retested` separately.
9. E8: a read-only `LearningState` endpoint that labels each estimate (name, model, evidence count, interval,
   freshness); Skills/Progress show the label instead of a bare "mastered". No model is merged or removed.
10. E12: when an item is pulled or its key corrected, append a `evidence_qualified` event to mistakes that rest
    on it and show "this question is under review; it does not count against you".

**Later phases (not started; need product decisions)**: intervention episodes and catalogue (brief s6.2/9.3),
SME-approved cross-exam concept map (E9), CMS learning-design fields (section 5 gaps), admin learning-loop funnel
and metric dictionary, de-identified research export, and the evaluation protocol. None of these should start
before Phase 1 passes its tests.

## 8. Acceptance tests for Phase 1

Every item in the brief's section 14 "Diagnosis", "Remediation" and "Event ingestion" lists maps to a test:
suspected-only on one trap; same item twice; proven step; hinted answers never count; review cannot unlock early;
**a failed review/transfer resets**; duplicate request counts once; a crash between attempt and learning event is
repaired by reconciliation; "Beat this" advances the same record Fix my mistakes shows; pulled origin qualifies
evidence; north-star denominator excludes items that cannot elicit the pattern; erasure removes every new column.

## 9. Phase 1a: implemented (16 Nov 2026)

| # | Change | Where | Tests (`tests/test_v22_learning_ledger.py` unless stated) |
|---|---|---|---|
| E1 | Any wrong answer on the delayed review or transfer check sends the record back to `practising` (streak 0, review cleared). | `learning.attempt` | failed review / failed transfer reset |
| E1b | Found while fixing E2: after a wrong answer that was not this pattern, the same item was served again and a second (now correct) answer counted. Each served item now counts once; a second answer replays the first result. | `learning.next_item`, `attempt` | item not re-served; second answer replayed, not counted |
| E2 | `learning_events` is append-only: the record id is resolved before the attempt event is written; `context_mistake` keeps the remediation context. No `UPDATE learning_events` remains. | `learning.py`, migration `0015_learning_ledger.sql` | earlier ledger rows unchanged byte for byte |
| E3/E11 | One logical attempt id (`attempt:<attempts.id>`) shared by attempts and learning events; `Learning.reconcile` replays lost events idempotently, on opening Fix my mistakes and via `tools learning-reconcile` (daily). Attempts before the migration are never replayed (watermark). Mock evidence uses the stored attempt; voided and withdrawn mock items are never evidence. | `learning.reconcile`, `app_routes`, `tools.py` | crash after attempt is repaired once; pre-migration attempts ignored |
| E4 | Unique `(student, idem)`; practice, mock, check (hash of question, verdict and working) and remediation keys are server-derived. A retry or a repeated check returns the first result. | `learning.observe`, `api._learn_from_check` | same key counts once; three identical checks = one attempt |
| E5 | Targeted practice no longer writes `mistake_progress`; "Try a fresh question for this mistake" (practice, checker, mock review) opens the Fix my mistakes record when one has a step to do, and offers a lone twin as practice only otherwise. The misleading "scheduled for a spaced review" text is gone. | `practice.py`, `web/app.html` | `test_targeted_remediation.py`, `test_product_frontend_contracts.py` |
| E6 | A hinted wrong answer is recorded but never corroborates; confirmation needs two different items answered independently, or a proven checker step. | `learning._observe` | hinted second item stays suspected |

Not changed: the mastery definition (two independent twins, a review that cannot unlock early, a different-template
transfer), the checker, the models (Elo, BKT, Beta), the UI layout. Phase 1b followed the same day (section 10).

## 10. Phase 1b and maths coverage: implemented (16 Nov 2026)

**Evidence and honest measurement**

| # | Change | Where | Tests |
|---|---|---|---|
| E10 | Every attempt and served event records `item_version` (hash of the question as served), `template_family` and `rule_version` (`learning.RULES_VERSION`). | `learning.py`, migration `0016_learning_versions.sql` | `test_v22_learning_ledger.py` |
| E7 | Recurrence after mastery counts a pattern as "met again" only when a later question could bring it back (it has a wrong answer for that misconception). `mastered_not_retested` is reported separately, never as "stayed fixed". | `memory.north_star` | `test_v17_memory.py` |
| E8 | `GET /v1/learning/state`: per skill, the practice estimate (adaptive ability model), the checked-work estimate (BKT, labelled provisional) and the mistake patterns, each with its meaning, model and evidence; nothing merged into one score. Skills screen says its level is a practice estimate and shows "N mistake patterns being fixed" beside it. | `app_routes.py`, `web/app.html` | `test_v22_learning_ledger.py` |
| E12 | A pattern whose origin question is pulled is qualified ("under review, does not count against you"), skipped by Today's next action, and counts again when the question is restored. History is kept. Derived at read time from the pull record, so restore needs no repair. | `learning.mistake`, `next_action` | `test_v22_learning_ledger.py` |

**Maths coverage for SAT Math, GRE Quant and GMAT Quant** (`templates_v22.py`, 37 new misconceptions, 47 new
family registrations; `tests/test_v22_math_coverage.py`)

| | Before | After |
|---|---|---|
| Skills with no generator (no fresh question could be served) | SAT 1, GRE 7, GMAT 1 | 0 |
| Skills with 2+ template families (a genuine transfer check) | SAT 3/16, GRE 0/18, GMAT 0/7 | SAT 16/16, GRE 18/18, GMAT 7/7 |
| Bank misconceptions with a twin family that sets that trap | SAT 41/41, GRE 14/19, GMAT 10/11 | SAT 47/47, GRE 39/39, GMAT 13/13 |
| Thinnest skill in the served bank | 2 items (SAT lines and angles) | 40 items (every maths skill) |

How it is verified, for every maths family on 60 seeds: the item validates against the cartridge, the key grades
correct, every distractor grades to the misconception it names, options are distinct, and each family yields 20+
distinct questions (older families keep their ids, so they are held to 10). Every new family passes the CMS item
validator, including "givens true at the key". The real checker judges each new family's own worked solution
correct (no false accusation) and names the right misconception for every trap answer. And on **every skill of
all three cartridges** the full loop runs: diagnosed mistake, two fresh twins, delayed review, a transfer question
from a different family, mastered.

Bank top-up: `scripts/build_math_coverage.py` writes `generated/coverage2026.jsonl` (SAT 67, GRE 185, GMAT 26
items) so every maths skill has at least 40 items; a test keeps the files equal to the builder. Live bank
at the time: 8,412 items (7,895 on 17 Nov 2026 after the Round 3 retirement). 161 of the 278 new items carry givens and key values, so the checker can prove a student's line
right or wrong; the others (ratios, probability, arcs, medians, QC) check the final answer and traps only
(content-audit `no_machine_key`: 4,955 warnings, 0 errors).

Not changed: older template families (a twin id must regenerate the same question forever), the mastery rules,
the models. Next (needs product decisions): intervention episodes and catalogue, SME-approved cross-exam concept
map, CMS learning-design fields, admin learning-loop funnel and metric dictionary, research export.

## 11. Round 1 of the Final brief: implemented (16 Nov 2026)

| Brief item | What changed | Where | Tests |
|---|---|---|---|
| s14, acceptance 1: every modality into one attempt model | Typed, direct photo, reviewed-and-confirmed photo, handwriting transcription (photo pages) and the writing pad all reach the learning engine through `api.remember`, with the input mode on the evidence (`detail.input_mode`). Before, only typed checks did. One idempotency key per question + verdict + working as read, so the same working typed and photographed is one attempt. | `api.py`, `transcribe/routes.py` | `test_v22_modalities.py` |
| acceptance 2: uncertain transcription needs confirmation | Unchanged rule, now proven end to end: nothing reaches the engine until the student confirms the uncertain lines. | | `test_v22_modalities.py` |
| s9, s19: one canonical remediation episode | `remediation_episodes` (migration 0017): each attempt to fix a pattern is its own episode (`first` or `recurred`; `open`, `completed`, `superseded`); every serve, hint, repair, attempt and diagnosis carries `episode_id`. A returning pattern opens a new episode instead of overwriting the last. | `learning.py` | `test_v22_episodes_repair.py` |
| s6: pattern rules | Two questions from the same generator are not independent evidence: confirmation needs two different template families (or a proven step). Student language follows the evidence: incident (seen once), possible (seen twice), recurring (3+ times on 2+ kinds of question), returned (came back after a fix), skill gap (no single pattern). | `learning._pattern`, `_observe` | `test_v22_episodes_repair.py` |
| s7 step 3: repair | When the mistake came from checked working with a PROVEN wrong line, Fix my mistakes first asks the student to rewrite the working from that line; the lines before it are kept and the same code-only checker judges the result. Optional ("Skip to a fresh question"), logged as `repair` events, never counted as mastery. A final-answer mistake or a "take another look" result offers no repair (s2: weaker modes stay transparent). | `api.learning_repair`, `learning.repair_context`, `web/app.html` | `test_v22_episodes_repair.py`, `e2e/test_e2e_core_loop.py` |
| s18: other exams in Explore | `catalog.py`: open now SAT Math, GRE Quant, GMAT Quant and GMAT Data Insights. Coming soon: ACT, LSAT, IELTS, TOEFL, SAT Reading and Writing, GRE Verbal, GMAT Verbal, writing and speaking, and full-length mocks (each needs an English section). The server refuses them with `coming_soon`; the app hides them from pickers, the menu and Today, and lists them on a Coming soon page; the site marks the hubs. Content stays in the bank and the CMS. `PREPZY_COMING_SOON=none` reopens everything. | `catalog.py`, `app_routes.py`, `api.py`, `web/app.html`, `scripts/build_site.py` | `test_v22_catalog.py`, `e2e/test_e2e_core_loop.py` |

Decision recorded: GMAT Data Insights stays open (quantitative and data reasoning, data sufficiency checked by code).
Rounds 2 (CMS learning design, expert sign-off, admin loop view, research export) and 3 (My Learning, menu,
mobile and motion) followed; see sections 12 and 13.

## 12. dev(6) review: adopted (16 Nov 2026)

| Review item | What changed | Where | Tests |
|---|---|---|---|
| P1: one logical check = one record | Supersedes the Round 1 text key. Each check carries an **attempt key** (the app makes one per submission; a photo ticket and a transcription version are their own keys). `check_attempts` (migration 0018) holds the result for a 1-day retry window: a retry with the same key replays it and adds nothing to `attempts`, `learning_events`, the skill profile, usage or analytics. A deliberate re-submission gets a new key and is a new attempt, even with the same text. | `api.remember`, `api.replay_check`, `web/app.html` | `test_v22_learning_ledger.py`, `test_v22_modalities.py` |
| P1: analytics name the real input | `answer_checked.source` is typed, photo, photo_confirmed or transcription_*; before, every check was "photo". | `api.SOURCE`, `analytics._SOURCES` | `test_v22_modalities.py` |
| P1: direct photo, positive and negative | A confidently read direct photo reaches every store once; an uncertain one returns `confirm_reading` and is never evidence. | | `test_v22_modalities.py` |
| P2: transfer evidence from constructed work | On a step-checkable transfer question (givens and key values, code checker configured) the student must show working; a correct answer counts only when the working checks correct. Otherwise the answer is logged, uncounted, with the checker's verdict. Mastery records `evidence: worked` or `answer`, and the app says which ("Fixed with your working checked step by step" / "Fixed on final answers"). Step-checkable items are preferred for transfer. | `learning.attempt`, `learning._choose`, `app_routes.loop_*` | `test_v22_episodes_repair.py` |
| UX: pattern badge | The evidence badge shows Confirmed / Not confirmed yet / No single pattern; the occurrence line comes only from the server's pattern, so the two cannot disagree. | `web/app.html evidenceHtml` | e2e core loop |
| UX: how it was checked | Every check result says how it was checked (proof, known trap, take another look, final answer only). | `web/app.html checkBasisText` | e2e core loop |
| UX 1: phone tab bar | Today, Practice, Check, Fix and More; My plan and Mock exams move into More. | `web/app.html PRIMARY_TABS` | `e2e/test_e2e_core_loop.py` |
| Housekeeping | `src/prepzy_global/attempts.py` is marked as an unused prototype (the ledger is the attempt model). `release.calibration_fingerprint` is documented as deliberately empty until a versioned calibration file ships. `scripts/regression.sh smoke` passes in about 25 s here; the reported stall did not reproduce. | | |

Not adopted this round: writing-pad repair (needs transcription V2, which stays off in production); splitting
`web/app.html` (deferred, no behaviour change).

## 13. Round 2 and Round 3: implemented (16 Nov 2026)

| Item | What changed | Where | Tests |
|---|---|---|---|
| CMS learning-design fields | Optional `learning` block on an item: `prerequisites` (skill ids of the cartridge), `step_checkability` (`full` needs givens and key values; `answer_only` turns off the working requirement), `remediation_objective`, `hints` (1-4: the item's hint ladder), `transfer_eligible`, `cognitive_demand`. Unknown fields are refused. Every field is used: hints replace the generic ladder, `transfer_eligible: false` keeps an item out of transfer, the objective and prerequisites are shown on the mistake, the CMS editor says what evidence the item can give. Evidence thresholds are not per item: they stay versioned engine rules so outcomes remain comparable. Items without the block keep their content hash. | `cartridge.parse_learning`, `cms_content.learning_summary`, `learning.py`, `web/cms.html`, `web/app.html` | `test_v22_learning_design.py` |
| Expert sign-off of cross-exam mappings | `concept_mapping_reviews` (migration 0019, append-only). Evidence is pooled or borrowed across exams only through mappings whose latest review approved exactly the concept the map names today, at both ends; unreviewed, rejected or since-changed mappings keep a skill inside its own exam (and its prerequisite hints off). A rejection needs a reason; decisions need `concepts.review` (approver, admin) in the exam's scope and are audited. CMS page: Concept mappings. **At launch nothing is approved, so nothing crosses exams until an expert signs off.** | `intelligence.ConceptMappings`, `cms_concept_routes.py`, `web/cms.html` | `test_v22_concept_mappings.py`, `test_v15_intelligence.py`, `e2e/test_cms_ui.py` |
| Admin view of the loop | `GET /v1/admin/learning-loop` (admin token): funnel practised, reached review, reached transfer, mastered (each over the stage before), repair tried and correct, mastery with worked steps, returns after mastery, hinted answers, how episodes started. Unit: remediation episode, current rules version. Wilson 95% intervals, suppression under 5 students, adults only, no text or ids. Admin page tab: Learning loop. | `learning_metrics.py`, `analytics_routes.py`, `web/admin.html` | `test_v22_learning_metrics.py` |
| Research export | `python -m prepzy_check.research_export --out DIR`: episodes.csv, events.csv, manifest.json (version, rules versions, population, definitions, row counts, SHA-256). Adults only; learner and episode ids are HMACs under a random key that is not kept; no free text; days since first episode instead of dates; cartridges under 5 students left out; never overwrites. | `research_export.py` | `test_v22_research_export.py` |
| Palm rejection | On the writing pad: after a stylus is used, touch never draws; a broad contact patch is a palm; a pen landing during a touch stroke removes that stroke; only the pointer that started a stroke extends it. | `web/app.html inkMount` | `e2e/test_e2e_ink_pad.py` |
| Motion | The current ladder step, the check basis and the learning goal settle in; reduced motion turns it off. | `web/app.html` | |
| Site copy | Home, exams index, exam hubs, guides, FAQ, fact sheet and llms text no longer claim ACT Math checks, full-length tests for every exam, or IELTS/TOEFL/writing features: they say what is open (SAT, GRE, GMAT maths and GMAT Data Insights) and what is coming soon. Benchmark slices on the trust page are unchanged (historical). | `site_content.py`, `scripts/build_site.py` | `test_site.py`, `test_v19_seo.py` |

Deferred: the My Learning page (Round 3) and splitting `web/app.html`.

## 14. dev(7) review: what was adopted (16 Nov 2026)

Scope decided with the product owner: the core value proposition first; guardian-consent and retention wording are
out of scope for this round (P0.3 deferred, transcription V2 stays off).

| Review item | What changed | Where | Tests |
|---|---|---|---|
| P0.1 transfer targeting | A transfer question must come from a different family AND be able to elicit the SAME misconception (it declares the trap, and grading the trap answer names it: the twins' runtime check). Generated fallbacks pass the same check. Without such a question nothing is served for the transfer step and the pattern stays "fixed on fresh questions", never mastered; the app says why. A failed transfer may be followed by a fresh question of the same transfer family. Families: an author-declared `learning.template_family`, else the generator, else a structural fingerprint of a hand-written item (numbers and variable letters normalised), so near-identical hand-written questions are one family. | `learning._choose`, `learning._template`, `learning.sets_trap`, `app_routes.loop_next` | `test_v22_transfer_targeting.py` (the review's four counterexamples), `test_v22_math_coverage.py`, `test_lsat_logic.py` |
| P0.1 coverage | New content KPI: for each skill + misconception the bank diagnoses, is a targeted transfer possible (two generator families, or three families)? Shown in the admin Learning loop tab and guarded by a floor test that may only rise. Eight new transfer families (`templates_v22_transfer.py`: fee word problems, discount reversals, percent decreases, map scales, mixtures, target averages, someone leaving a group, repeating events) raised it from 4/64 to 10/64 (SAT Math), 5/59 to 17/59 (GRE Quant) and 0/23 to 13/23 (GMAT Quant); GMAT Data Insights 4/9. The rest is the content backlog. Transfer families are not used for the bank top-up, so served ids do not change. | `learning_metrics.transfer_coverage`, `templates_v22_transfer.py`, `web/admin.html` | `test_v22_math_coverage.py` |
| Checker fix found on the way | Off-bank (pasted) percent-decrease questions were keyed as a negative change, so a correct "50" was marked incorrect. Now keyed as a positive decrease, with the new-value trap computed the same way. | `offbank.py` | `test_v22_transfer_targeting.py`, release benchmark |
| P0.2 check lifecycle | `check_attempts` is a state machine (migration 0020): `processing` (claimed with a lease, before billing), `checked` (result stored first), `completed`, `failed` (unit refunded). A duplicate during processing gets 409 `check_in_progress` and is never checked or billed; a dead request's claim is taken over without billing twice (`billed`); each downstream write (learning, analytics, profile, attempts row) runs once and is recorded in `steps`, so a retry or `reconcile_checks` (every 10 minutes in the app) finishes only what is missing. Only the unique-key conflict is treated as a duplicate. Retention purges only completed or failed rows. Any failed check now returns its unit. | `api.claim_check`, `bill_check`, `fail_check`, `remember`, `finish_check`, `reconcile_checks` | `test_v22_check_lifecycle.py` (fault injection at each boundary, concurrent duplicate, dead claim, checker failure) |
| P1.1 remediation concurrency | A serve carries a key taken from the state the decision was made on; an answer carries its existing key. Two requests at once collide on the key and the second returns what the first committed. | `learning.next_item`, `learning.attempt` | `test_v22_remediation_concurrency.py` |
| P1.3 My learning | One page per maths section: being fixed now, fixed but not yet confirmed (and why), fixed (with how it was shown: checked working or final answers), and skills with the practice and checked-work estimates side by side, never merged; "not enough evidence yet" under five answers. | `web/app.html viewLearning`, `/v1/learning/state` | `e2e/test_e2e_core_loop.py` |
| Test command | `python -m pytest` works without PYTHONPATH (`pythonpath = ["src", "."]`). | `pyproject.toml` | full suite |

### Prepzy.ai developer code (components.zip, Dashboard_Chat_Doubt_Solver_Logic.docx)

The React components (Atlas chat, Vedica review chat, composer with photo, voice and ink) belong to the Prepzy.ai
Next.js monorepo (`@prepzy/design-system`, `@/features/*`) and cannot run in this single-file app; their patterns are
kept in mind for a later front-end migration. The doubt-solver LOGIC was adopted as **Solve it step by step**
(`guided.py`, migration 0021, `#solve/<section>/<question>`), with three deliberate differences: the solution is the
bank's verified one (no model writes it); each step the student writes is judged by the code-only checker (no model
classifies "progressing / stuck"); and the help ladder escalates only when the student asks (key idea, method, next
step, next step, full solution). A guided solve is logged as a non-independent `guided` event and makes the question
"seen", so it is never later used as independent evidence. Sessions are durable (the Prepzy.ai ones lived in memory).
The dashboard chat (textbook retrieval, subject routing, Hindi/Hinglish) is CBSE-specific and not used here; Ask
Prepzy already covers open questions. Tests: `test_v22_guided.py`, `e2e/test_e2e_core_loop.py`.

### Not adopted this round, and why
* P0.3 consent and retention wording: out of scope by decision; transcription V2 stays off.
* P1.4 repair on the writing pad: needs transcription V2.
* P1.5 research consent: the export stays internal-only until a research-consent decision is made.
* Checker accuracy on real student work: needs a held-out, teacher-labelled dataset; nothing here claims a gain
  beyond the off-bank decrease fix.
