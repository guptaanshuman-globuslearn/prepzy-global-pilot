# Round 3: exam-level question banks, consent, control plane (16-17 Nov 2026)

This round followed `PREPZY_NEXT_STEPS_BRIEF.md`. The owner's decisions are in `OWNER_DECISIONS.md` (D1-D11). The
owner reported that the questions were not at SAT, GRE or GMAT level, and the first level audit confirmed it.

## 1. Question level (Workstream A)

| Item | Done | Evidence |
|---|---|---|
| A1 blueprints | `content/BLUEPRINTS.md`, from College Board, ETS and GMAC pages fetched 16 Nov 2026; approved by the owner (D10) | sources table in the doc |
| A2 level audit | `level_audit.py`: steps, concepts, context, band, below-level flag and wrong options tied to a misconception, per item, by code; `tools level-audit`; report in `reports/level_audit/` | `tests/test_v22_level_audit.py` |
| A3 retire and relabel | GSM8K removed from SAT and GRE (800 items, D2; re-import refused by code). The retirement overlay (`cartridges/<cid>/retired/level.json`, written by `bank_gen --retire`) removes 684 SAT, 825 GRE and 538 GMAT template and imported items that are below level, or that duplicate a SAT stem in GRE/GMAT, and relabels the difficulty of 1,549 remaining items from their measured band. The item files are unchanged, so every decision is reviewable and reversible | `tests/test_v23_exam_bank.py` |
| A4 generation | 233 exam-level families (SAT 91, GRE 91, GMAT Quant 51) across every skill and the three bands. Drafted by `gpt-5.5-2026-04-23`, verified by code on 200 seeds (keys and every trap re-derived, no seed below level, measured band reaches the target) and confirmed by `gpt-5.4-2026-03-05`. They supply 2,330 bank items: SAT 910, GRE 910, GMAT 510 | `families/bank/*.json`, `reports/generation/bank_decisions.jsonl` |
| A5 distractors | Every wrong option of every new item maps to a named misconception (code gate). 345 new misconceptions were proposed by the drafter and accepted only when the confirming model judged each one a genuine, distinct student error (`families/library/misconceptions.json`, hash-checked on load). Share of wrong options tied to a misconception: SAT 57% to 69%, GRE 21% to 63%, GMAT 30% to 66% | level-audit report |
| A7 separation | No stem is shared between SAT and GRE/GMAT (172 before) | ratchet test |

**Level audit after the round** (rules `level-2026-11-16.1`):

| Bank | Items | Below exam level | Band 1 / 2 / 3 | In context | Median steps |
|---|---|---|---|---|---|
| SAT Math | 2,296 | 3 (0.1%) | 796 / 652 / 848 | 35% | 3 |
| GRE Quant | 1,746 | 72 (4%) | 564 / 460 / 722 | 34% | 4 |
| GMAT Quant | 914 | 1 (0.1%) | 209 / 291 / 414 | 44% | 4 |
| GMAT Data Insights | 338 | 131 (39%) | 233 / 79 / 26 | 40% | 2 |

Before the round, 33% of SAT, 51% of GRE and 53% of GMAT Quant items were below level, and band 3 held 31, 41 and 4
items respectively.

**Spend:** US$116.12 of the US$150 cap (drafting US$111.24, confirming US$4.88). Every call is logged in
`reports/generation/spend.jsonl`.

**Gaps (named, not hidden):**
1. GMAT Data Insights, GRE quantitative comparison and GRE data-interpretation sets are not expressible in the spec
   format. The DI bank still fails the level gate (a strict expected-failure test), and the GRE QC items are the
   older ones.
2. Most of the 345 generated misconceptions live in one family (64 are used by two or more), so a pattern diagnosed
   with one usually has no transfer family. It stops honestly at "fixed on fresh questions" and is excluded from the
   14 named transfer gaps. Five ids were reused by a second family with a slightly different meaning, and about five
   names are duplicates under different ids. A later run now refuses to redefine an id; merging the duplicates is
   queued.
3. Four accepted GMAT families were lost when a hung request was stopped; their drafts are cached, so a re-run is
   cheap.
4. The level flag is a measured proxy. A sampled independent audit by a fresh reviewer (A8) is still to run, as is
   difficulty from live item statistics (IRT).
5. Twins for patterns that originate on retired template items still come from those templates. They practise the
   pattern, but at the older level.

## 2. Remediation and sessions (Workstreams B, C)
- **B1:** noisy learners (guesses, slips, partial learning, forgetting) in `scripts/simulate_learners.py --noisy`;
  report in `reports/simulator_noisy.json`: 4,212 simulated learners, 4,184 mastered, 1 false mastery
  (0.02%), 28 never finished. False mastery below 2% is a test. The noise parameters are assumptions, not
  measurements.
- **B2:** retention checks after mastery at about 7, 21 and 60 days, each on a fresh question; a wrong answer
  reopens the pattern with a new episode (rules `le-2026-11-16.5`).
- **B6:** the same answer twice replays the first result (`200`, `replayed: true`, no allowance used); a different
  answer is `409`, and a refused answer is refunded.
- **C1:** `GET /v1/practice/sessions/active` and a "Continue your set" card on Practice.
- **C2 (part):** typed working is kept per question across a refresh or sign-in in session storage.
- **C4:** time per answer is sanitised on the server.

## 3. Consent and legal (Session 1)
Sign-up requires accepting the current Terms and Privacy versions. Research consent is optional and off by
default. Every acceptance is a `legal_acceptance` row (migration 0022), with erasure, retention and export
covered. A changed version asks the student again. The research export includes only adults who opted in. The
guardian consent text v2 matches the Privacy Notice on photo retention.

**Single sign-on (Round 4).** A Google or Apple sign-up has no checkbox, so it starts with no `legal_acceptance` row and
`legal.required` lists both documents (`legal.first_time` is true). The server, not the prompt, enforces this: the
stale-terms gate (`consent.install_legal_gate`) answers `403 legal_reaccept_required` on every gated route until the
student posts `POST /v1/me/legal {"accept": [...]}` (an allowed route). The first acceptance of a document by an SSO
account is recorded with method `sso_signup`; later ones are `reaccept_prompt`. SSO accounts stay gated even when
`PREPZY_REQUIRE_TERMS=0`. Accepting the same version twice writes one row. Age, the guardian gate and AI-processing
consent are unchanged and separate. No new table: `legal_acceptance` is already in erasure, retention and export. Counsel markers stay until counsel signs off.

## 4. Control plane (Workstream D, first slice)
The approved role table (D6) is in force. Ask Prepzy's daily allowance is a CMS usage limit. Feature flags
(`flags.py`) support exams, plans and cohort percentages. Transcription V2 has its staged 5/25/100% rollout and
automatic pause (D8). Not yet built: the control room, marketing blocks and claims registry, lifecycle templates,
and per-student limit overrides.

## 5. Not done in this round
- Workstream E: writing-pad work, the one-assistant chat contexts (the owner's Word document is in
  `docs/inputs/`), the demo and separate SAT and GRE/GMAT entry points.
- Workstream F: the lifecycle engine and outcome analytics.
- B3, B4 (the spec format for inequalities, QC and tables), B5, B7, C3, C5-C7.
- **Release benchmark (17 Nov 2026, `reports/v022_round3_benchmark.md`, 150 cases per template):** in scope (SAT
  Math, GRE Quant, GMAT Quant, GMAT Data Insights), **11 of 20 in-scope slices pass; 9 fail on abstention** (27% to
  76%; the gate is 15%). There are 0 wrong verdicts and 0 correct steps marked wrong in every slice. The full table,
  which also holds 12 ACT and 2 LSAT slices (coming-soon exams), is 27 of 36. This blocker predates the round and still blocks
  a release; the trust page now shows this run instead of v0.19's.

## 6. Independent review (a fresh helper, 17 Nov 2026)

The reviewer solved **53 generated items by hand** (SAT 18, GRE 18, GMAT 17) and found **0 wrong keys** (95% upper
bound 5.7% by the rule of three). It also found no ambiguous stems and no item needing a calculator on GMAT.
**5 items were below or borderline exam level (about 9%)** and 2 had grammar errors ("A auditorium"). A code scan of
all 2,330 items found no duplicate options, no trap equal to the key and no item with more than one key.

| Finding | Severity | Status |
|---|---|---|
| Bank item ids with underscores were not recognised as one family, so a transfer could come from the same family | blocker | **fixed** (learning and reports regexes; test) |
| A report against a bank item did not stop twins from that family | blocker | **fixed** (same regex) |
| The transcription auto-pause had no caller | blocker | **fixed**: a daily job (`python -m prepzy_check.flags --check-transcription`) counts lines read and corrected since the stage was set |
| Retention checks counted hinted answers and were never offered as the next action | major | **fixed** (independent answers only; offered on Today) |
| A possible minor's research yes could start counting on a later birthday | major | **fixed** (refused for possible minors; only a yes given as an adult counts) |
| Guardian approval of text v1 ("photos not stored") still allowed handwriting review | major | **fixed** (a possible minor needs approval of v2; status reports the approved version) |
| A CMS-published revision could bring back a retired item | major | **fixed** |
| The level audit can be gamed by padding solution lines, and few items measure band 1 | major | **open**: the measured band saturates, so the band gate rarely rejects anything. Next: count distinct operations, not lines, and add the sampled model judgement (A2) |
| SSO sign-up creates an account without a Terms record; acceptance is enforced only by the in-app prompt | major | **fixed**: the stale-terms gate already refused an account with no record; it now also holds when `PREPZY_REQUIRE_TERMS=0`, and the in-app prompt's accept is recorded as `sso_signup` (see section 3) |
| Retention stages are timed from mastery, so a late check bunches the next ones | minor | open |
| Twins of retired template families can still be served by id | major | open (gap 5 above) |
| Duplicate generated misconceptions; near-duplicate items within a family; "A" before a vowel | minor | open (A5 clean-up job) |
| Flag filters for plan or exam are not passed at every call site; no minimum time between stages | minor | open |

**Follow-up, 17 Nov 2026:** the below-level items the line-count audit still flagged were retired (GRE 34, GMAT Quant 1;
the 3 SAT items are test fixtures and stay), leaving GRE 1,712 and GMAT Quant 913 served items, and the audit was
changed to count distinct operations. Numbers above are as of the end of the round (historical, not current); the served banks on 18 Nov 2026 are SAT 2,296, GRE 1,832 and GMAT Quant 993, see `docs/60_LEVEL_AUDIT.md`.
