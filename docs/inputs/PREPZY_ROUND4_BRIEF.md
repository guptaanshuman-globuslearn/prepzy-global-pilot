# Prepzy Global: Round 4 brief for Claude (consolidated; paste everything below the line)

---

You are continuing **Prepzy Global** (v0.22.1-dev, after Round 3 / "dev(10)"). Read first: `docs/57_ROUND3_EXAM_LEVEL.md`,
`docs/OWNER_DECISIONS.md`, `docs/learning-engine/03_REMEDIATION_LOGIC.svg`, `docs/inputs/DASHBOARD_CHAT_DOUBT_SOLVER_LOGIC.md`,
`NEXT_SESSION_PROMPT.md`. This brief replaces the "Priorities, in order" list in `NEXT_SESSION_PROMPT.md`. It combines an independent
review by the owner's reviewer with a second, external review (OpenAI) of your Round 3 build. Keep every working rule in
`PREPZY_NEXT_STEPS_BRIEF.md` section 0.

## V. Vision, goals and non-goals (the reference for every decision in this brief)

**Write this into `docs/VISION.md` in Session 4.0**, get the owner's sign-off **[APPROVAL]**, and make it the single source for the README, the site's "about" and
"how it works" copy, the CMS home and the claims registry. When a feature, claim or priority conflicts with this section, this section wins and you say so.

**Vision.** Prepzy is the exam-prep product where a student's maths performance on the SAT, GRE or GMAT measurably improves because **every mistake is found,
understood, repaired and proven fixed**, with no human in the loop and with answers a student can trust because **code, not a model, decides what is correct**.

**Who it is for.** Three separate student populations: SAT students (many are minors; guardian rules apply), GRE students, and GMAT students (GRE and GMAT can overlap).
Do not blend their content, plans, copy or analytics. Open scope now: **SAT Math, GRE Quant, GMAT Quant and GMAT Data Insights**. ACT, LSAT, IELTS, TOEFL and the English sections stay
"coming soon" until each meets the same standard.

**The promise, in the student's words.** "I practise, Prepzy shows me exactly where my working went wrong, explains why I make that kind of mistake, gives me a different
question that tests the same thing, and does not call it fixed until I get it right later, on a new question. My score goes up."

**What must be true for the promise to hold (the product's five commitments):**
1. **Correct.** Answer keys and verdicts are proven by code; models draft, parse and explain, and are never the authority. When Prepzy cannot prove something it says so.
2. **Diagnostic.** It finds the first wrong step in the student's own working (typed, photographed, or written with finger or stylus) and names the underlying misconception.
3. **Remedial.** Each mistake becomes a tracked pattern that moves through practising, review, transfer and mastery, and reopens if it returns. "Mastered" only ever means proven on a different question after a delay.
4. **Exam-level.** The questions are built to the published blueprints at real exam difficulty, with honest, dated evidence for that claim, not adjectives.
5. **Effortless.** Phone, tablet and laptop all feel natural; writing by hand is a first-class input; a student can leave and return anywhere without losing work or context.

**Goals, and how each is measured.** Targets marked (proposed) are for the owner to confirm **[APPROVAL]**; do not publish a target as a claim until it is measured.

| Goal | Measure | Today | Target (proposed) |
|---|---|---|---|
| Trust in verdicts | wrong-verdict and false-alarm rate on the labelled checker corpus, 95% upper bound | not measured on unfamiliar work | 0 observed, upper bound under 1%, in-scope |
| Usefulness of the checker | coverage: share of submitted working it can judge, by exam and input type | off-bank abstention 26% to 75% | typed at least 85% (proposed); handwriting measured separately |
| Right diagnosis | share of injected misconceptions named correctly | not measured | set after the first measurement; report with intervals |
| Real remediation | share of diagnosable patterns that can reach transfer-verified mastery | SAT 74%, GRE 67%, GMAT 65% | at least 95% per exam |
| Exam-level content | independent audit: wrong-key upper bound; below-level rate; hard share | not run; hard 14% to 18% | wrong-key upper bound published; hard at least 30%, easy at most 25% |
| Students actually improve | pre/post mock gain with intervals, consented cohort | **no real-student data** | measured in the closed beta; no gain is claimed until then |
| Stickiness | activation, week-1 and week-4 return, mistakes reaching mastered per active student | not measured | baselines from beta, targets set then |
| Seamless experience | task completion on phone, tablet, laptop; sessions resumed after interruption; writing-pad accuracy | untested on real devices | tested on real devices; resume tests green |
| Operability | time for the team to change copy, limits, content and exam status without a developer | partial | all of these from the CMS with audit and rollback |
| Safety and compliance | stale-terms enforced; erasure proven; minors gated | stale terms not enforced | enforced and tested; counsel-signed legal text |

**The moat, said plainly.** A look and feel, a chat window and a question bank full of model-written questions can all be copied in weeks. What is hard to copy is the
combination of: (a) **verified correctness**, a checker and bank whose errors are measured and published; (b) a **longitudinal misconception ledger** and the remediation
loop built on it, which improves with every consented student; (c) a **verified, blueprint-aligned bank with named traps and transfer families**; (d) **measured outcomes**
from real cohorts, which no competitor can fake. Spend effort in that order of defensibility; (a) and (c) are the work of this round, (d) is the work of the closed beta.
A feature that does not strengthen one of these four, or the student's experience of them, goes to the back of the queue.

## V.2 Commercial ambition and how Prepzy stands apart (the owner wants a big, category-defining product)

**Ambition.** Prepzy should be the product students and parents name first when they say "I need to raise my SAT, GRE or GMAT maths score", and a platform coaching
institutes build on. Correctness is the foundation, not the pitch: the pitch is **"the only prep that remembers every mistake you make, proves you fixed it, and makes
getting better feel like a game you are winning."** Trust makes people stay; delight and results make them tell others. Both are required; build trust first because
delight built on wrong answers collapses.

**Why a student would choose Prepzy over ChatGPT or any general LLM, and over the incumbents.** State these as product requirements; every one must be demonstrable in a 60-second demo:
1. **It is never confidently wrong.** An LLM will explain a wrong key with a straight face. Prepzy's answers and verdicts are code-proven, and it says "I can't prove this one" instead of guessing.
2. **It reads your own working, in your own hand.** Write on a tablet with a pencil or finger, or on paper and photograph it; it marks the exact line where you went wrong. A chat window cannot do this reliably.
3. **It remembers.** A persistent, named map of the mistakes you make ("sign error when you multiply an inequality by a negative"), with when it started, how often it returns, and when you beat it. An LLM forgets you tomorrow.
4. **It closes the loop.** Different question, same trap, a delay, then a transfer question. "Fixed" means proven, not "I understood the explanation".
5. **It is built for the exam.** Blueprint-aligned, exam-style questions with named traps, real timing, section tests and honest score ranges; GMAT Data Insights and GRE formats done properly.
6. **It tells you what to do next, and why.** A daily plan from your test date, your gaps and your due reviews, not an open text box.
7. **A tutor that will not give the game away.** Hint ladder, then the solution: it teaches rather than answers, and nobody can use it to shortcut a timed test.

**Make learning fun and fast, in ways that are tied to learning (not decoration).** Design a delight system whose game mechanics are the learning loop itself:
- **"Mistake hunter" progress:** each named mistake pattern is a visible creature or card the student defeats through the real mastery path (practising, review, transfer); beating one is a satisfying moment, and a returning one reopens it honestly.
- **Win moments within minutes:** first session ends with a concrete win ("you found and fixed your first mistake pattern"), shown with a before/after of their own working.
- **Short, flexible sessions:** 5-minute "fix one mistake" sessions, one-hand phone use, a clear stopping point, and instant restart where they left off.
- **Visible momentum with integrity:** streaks and goals that reward reviews and transfer wins, not raw question count; a weekly "what you no longer get wrong" report; honest score-range movement.
- **Instant, beautiful feedback:** the first wrong line highlighted in the student's own working, a one-sentence reason, a tiny worked example, then the twin question; fast enough to feel like a conversation.
- **Voice and pencil moments:** speak a doubt, scribble to check, tap to see a solution animated step by step; make these the signature interactions on tablet.
- **Social and parent layers, safely:** shareable progress cards without personal data, an optional weekly parent or guardian summary, study-buddy or class challenges for institute cohorts; all consented, never exposing minors' data.
- **Delight budget:** motion, sound and haptics are on a switch (reduced-motion and silent modes respected), tested for accessibility, and never block the learning path.
Run these as experiments in the beta (A/B within consent), keep what raises mastered-patterns-per-active-student and week-4 return, drop what only raises time on screen.

**Commercial engine (design it now, switch it on after the beta).**
- **Pricing and packaging:** keep the current free tier with daily limits as the acquisition hook (limits live in the CMS), single-payment prep passes as built; propose tiers per exam (SAT, GRE, GMAT), family plans for parents with several children, institute seats, and a "score-improvement guarantee" **only if** the beta data supports it **[APPROVAL]**. Regional pricing (INR and USD) already exists; extend it.
- **Unit economics, per student:** AI cost (OpenAI, Mathpix), hosting and payments against price, by plan, on the CMS control room; set a maximum AI cost per active student per month and alert when a cohort exceeds it; use the cost ledger already in `ai_cost.py`. Report contribution margin by plan monthly. **[APPROVAL]** on the target margin.
- **Funnel:** landing page to first "aha" (the first caught mistake) with measured conversion at each step; free-to-paid triggers tied to value moments (a mastered pattern, a due review, a mock) not to nags; abandoned-checkout and win-back lifecycle messages.
- **Growth loops:** referral that rewards both sides; shareable progress and "mistake beaten" cards; programmatic, genuinely useful public pages built from the bank and the blueprint (skill explainers, worked examples, free mini-diagnostic) for search, with unique content only, no duplicate thin pages; a free **"find your top 5 mistakes" diagnostic** as the main top-of-funnel hook.
- **Channels:** parents (guardian dashboard and consent flow doubles as a trust and conversion moment), schools and coaching institutes (the white-label API and an institute console with cohorts, seats and reports), creators and tutors (affiliate with tracked codes). Prepare a one-page institute offer and a pilot plan.
- **Retention and expansion:** lifecycle engine (4.6e); post-exam path (retake plan, adjacent exam such as GRE to GMAT overlap, which is where the overlap between those populations earns revenue).
- **Brand and marketing site:** an elegant, fast, honest site that sells the seven differences above with a live, interactive demo (try the working check on a sample problem with no signup), social proof only from real beta students, and no claim outside the claims registry.
- **Measure a commercial dashboard in the CMS:** visitors, sign-up, activation, paid conversion, ARPU, churn, CAC by channel, payback, AI cost per student, NPS or a one-question happiness score.

**Pace.** Differentiators 1, 3 and 4 depend on the checker and remediation work (Sessions 4.1 and 4.2), so that comes first; delight and growth are designed in parallel by their own helpers and shipped as soon as the loop under them is trustworthy. Do not wait for everything to be perfect to begin the design of delight.

**Non-goals for now (say no, and record why).** More exams before the open four meet the bar; a human tutor or grader in the loop; points and badges that do not track real learning; a
generic homework helper or a general-purpose chatbot; claiming official score prediction; using unconsented student data; competing on question count.

**Principles that settle disagreements.**
- Fail closed: abstaining is better than a wrong verdict; a hidden feature is better than a failing one.
- Say only what is measured, with the date and the build; "provisional" is an acceptable label, an unmeasured claim is not.
- One source of truth: the vision, claims, limits and exam status live in one place each and everything else reads from them.
- The student's time is the scarce resource: every screen answers "what should I do next, and why".

## 0. How to work this round

- **Ask questions.** Batch every question you have into one `AskUserQuestion` per session; do not guess on anything in the **[APPROVAL]** list. If you
  need more money, ask: give a table of jobs, estimated spend per job and the cap you propose. The owner has said more budget is available.
- **Use helper agents heavily, in waves.** Work that touches different files runs in parallel; do not serialise it. For each helper write a
  one-page contract (goal, files it owns, files it must not touch, acceptance test, spend limit). Suggested standing roster:

  | Helper | Owns | Never touches |
  |---|---|---|
  | Checker-eval builder | `eval/checker/` (corpus, generators, scorers) | `src/engine/` |
  | Checker engineer | `src/engine/`, `src/prepzy_check/checker.py` | content, web |
  | Content generator A / B / C (SAT, GRE, GMAT) | their exam's `families/bank/`, `reports/generation/` | other exams |
  | Independent auditor | `reports/audit/` only; may read bank files, **not** generator code | everything else |
  | Chat engineer | `assistant.py`, assistant routes, prompts | engine, content |
  | Chat red-team / simulator | `eval/chat/` | product code |
  | Student-app UI | `web/app.html` and its assets | CMS |
  | CMS UI / marketing | `web/cms.html`, marketing generator | student app |
  | Docs and consistency | `docs/`, README, release record, doc tests | code |
  | Test-suite speed | test layout, CI config | product code |
  | **Reviewer** (fresh each session) | nothing; reads diffs and re-runs everything | never saw the work being done |

- **Fresh reviewer at the end of every session**, who re-runs the tests, counts, benchmarks and screenshots from scratch and reports in the session note.
  Do not report a figure the reviewer did not reproduce.
- **Models.** Use OpenAI (the key is in the environment) for drafting, confirming, diagnosis proposals, transcription consensus, chat and chat evaluation. The owner
  asks you to use the `gpt-6-luna` model where it fits (chat, simulated students, red-team, long-context review). Pin a **dated** id whenever one exists; where only the alias
  exists, record the resolved model id returned in every response in the cost ledger and in `docs/`, and fail the release check if it changes silently. Mathpix is for
  handwriting only. Keys live only in the environment, never in the repo, logs, screenshots or reports.
- **Spend.** Each session states its cap; report spend per job against it; stop and ask before exceeding it.
- **Pushback is welcome.** If an instruction in this brief will not improve the student's outcome, say so in the session note and do the better thing.
- **No commit co-author lines** (existing rule). Commit messages follow the harness's attribution reminder only if the owner has not said otherwise.

**[APPROVAL] list (stop and ask, once, with a recommendation each):** new spend cap; difficulty targets per skill; benchmark scope and coverage floor;
the DI "coming soon" gate; marketing chat design; any change to what legal text says; any claim that moves out of "coming soon" or "not measured".

## 1. The one objective of this round

The reviewer's question, which both reviews share:

> When a student submits an unfamiliar SAT, GRE or GMAT maths solution, can Prepzy reliably understand the work, identify the first incorrect step,
> explain the underlying misconception and help the student solve a different question independently?

Today the honest answer is: **the remediation loop works; the first-wrong-step checker on unfamiliar work is not yet shown to.** The engine version
(`1.0.32-satgre-ref`) did not change in Round 3; Round 3 improved the content the checker meets, not the checker. Everything in Round 4 is ordered so that
this question gets a measured answer. Where this brief and the external review disagree, the owner's call is: **do not stop building the rest of the
product** (chat, history, CMS and the writing pad are all needed), but **no new exam, no new AI feature and no new marketing claim before Session 4.1 and 4.2 report**.

## 2. Findings you must act on (all checked against the code unless marked)

### 2.1 Release blockers (fix first, in Session 4.0)
1. **Legal re-acceptance is not enforced on the server.** `consent.legal_status()` only feeds the banner via `GET /v1/me`. Nothing on `POST /v1/practice/sessions`,
   the answer, check, assistant, transcription or billing routes reads `legal.required`. A student who has not accepted the current Terms can keep using the product.
   Fix: one dependency (or middleware) on every authenticated route except a short allow-list (`/v1/me`, `/v1/me/legal`, sign-out, data export, account erasure,
   health); respond `403 {"code": "legal_reaccept_required", "required": [...]}`; the app shows the accept screen on that code. Add a test that changes the version
   and then calls each protected route family. Also test the minor and guardian paths.
2. **The marketing FAQ still says practice questions include word problems from the GSM8K dataset.** GSM8K is retired (only `retired/gsm8k.jsonl` remains). Fix
   `site_content.py`, `web/index.html`, `web/facts.html`, `web/site_facts.json`, `docs/OWNER_DECISIONS.md` and `tools.py` references that state it as current. Add a test
   that every factual claim on the site is generated from, or checked against, code (counts, exams, limits, datasets, models). The FAQ also hard-codes free limits
   "15 practice questions, 3 working checks, 1 timed section"; read them from the CMS limits so they cannot drift.
3. **Benchmark headline is inflated.** "27 of 36 slices, 0 false alarms in every one of 36" includes 12 ACT slices, 2 LSAT slices (exams that are "coming soon") and GMAT
   Data Insights represented only by data-sufficiency cases. For the open scope (SAT Math, GRE Quant, GMAT Quant, GMAT DI) the honest figure is **13 of 22 slices
   pass; 9 fail on abstention** (SAT Algebra 26.6%, Geometry 60.1%, PSDA 41.7%; GRE Algebra 57.4%, Arithmetic 61.2%, Data Analysis 74.0%, Geometry 75.5%;
   GMAT Algebra 28.9%, Arithmetic 66.9%; release limit 15%). Report the in-scope figure everywhere (trust page, site, README, docs); keep the full table as an appendix.
4. **`test_bank_families_still_pass_the_bank_gates` checks every family against band 1** (`bank={"band": 1}`), not the family's own intended band, so it cannot catch a hard family
   that is really easy. Make it use each family's declared band and fail on mismatch.
5. **Ask Prepzy's system prompt says it supports "SAT, ACT, GRE, GMAT, LSAT, IELTS and TOEFL".** Only SAT, GRE and GMAT maths (and GMAT DI when it passes) are open. Scope the prompt
   and the guide fallback to the open exams, built from the same exam-status table the app uses, so chat cannot promise what the product does not do.
6. **Docs drift.** README line 23 and `NEXT_SESSION_PROMPT.md` say 8,412 items; `load_all` returns 7,895. Migrations text says "0001 to 0014". Make the doc-consistency test read item counts,
   cartridge counts, migrations, version, engine version, model ids and benchmark figures from code or `release_record.json`, and run it in the fast CI stage.
   **The owner has said documentation consistency is required**: at the end of every session the docs helper greps for every number, version, model id, exam status and
   claim in `README`, `docs/`, `web/`, `NEXT_SESSION_PROMPT.md` and the CHANGELOG, and the reviewer re-checks. Remove or label any reference to an earlier version or result.
7. **Phone UI bug:** the sign-up "I accept the Terms of Service and the Privacy Notice." row is laid out as flex children with stretched gaps and a stray full stop at 390 px. One wrapped
   sentence with links; same for the research-consent row; screenshots at 360, 390, 430 px in the session note.

### 2.2 Verified, but shared in meaning with the external review
- **Level audit is a heuristic** (lines of solution, keyword concepts, context wording, a computed band). A verbose solution can look hard. 1,505 of 2,330 generated items (64.6%)
  carry a label that differs from the measured band: this proves the label and the proxy disagree, not which is right. Treat both as unvalidated until the independent audit (4.3) reports.
- **Blueprint coverage** (`docs/content/BLUEPRINTS.md`): SAT 16 of 21 skills; GRE 18 of 20; GMAT Quant 7 of 11. Missing SAT: two-variable data, inference and margin of error, evaluating
  statistical claims, parts of geometry and algebra. Missing GRE: counting methods, coordinate geometry, quantitative comparison, data-interpretation formats. Missing GMAT Quant:
  combinatorics and probability, overlapping sets, inequalities and absolute value, work problems. GMAT DI: only data sufficiency is deep (203 items, 121 below level by the proxy; 131 of 338 DI
  items below level overall); table analysis, multi-source reasoning, graphics interpretation and two-part analysis are thin or missing.
- **Transfer coverage:** 281 of the 345 generated misconceptions have one family, 53 have two, 10 have three, 1 has four. Simulated mastery reach: SAT 74%, GRE 67%, GMAT Quant 65%.
- **The simulators measure plumbing, not learning.** The noisy-learner simulator (4,212 runs, false mastery about 0.02%) uses programmed guess, slip, learning and forgetting rates
  (`guess_mc 0.25, slip 0.08, learn_on_feedback 0.45, relapse 0.03/day`). It proves the state machine does not pass guessers; it does not prove students learn. Say that in the report, in the docs, and nowhere claim learning gain.
- **Full test suite:** not verified green by either reviewer; bank and generation groups time out. Split into fast, standard and nightly stages (Session 4.7).

## 3. Sessions, in order

### Session 4.0: blockers and honest basics (P0, one short session)
Items 2.1.1 to 2.1.7. Plus: a **claims test** (every number on the site is generated or asserted from code), the in-scope benchmark headline, and the `gpt-6-luna` model-id logging described in section 0.
Gate: the reviewer calls every protected route with a stale terms version and gets 403; the site claims test is green; docs consistency test reads from code.

### Session 4.1: Checker v2, the defining objective (P0)
Goal: raise the share of unfamiliar working the checker can judge **without ever** raising wrong verdicts or false alarms. The principle stays: **models propose, code proves; if code cannot prove, abstain.**
But the current checker leans on templates and stored extractors, so abstention is high off-bank (26% to 75%) and line-by-line proof coverage is low (GRE Data Analysis off-bank 4.4%).

a. **Build the evaluation first (before changing the checker).** A helper creates `eval/checker/`: a labelled corpus of realistic student working **not drawn from the generator's own templates**:
   - Sources: (i) real-style questions the bank does not contain (SAT, GRE, GMAT; written by the model in exam style, then independently key-checked); (ii) for each, **correct solutions in several styles**
     (terse, verbose, skipped steps, unconventional but valid methods, words and symbols mixed, units, units omitted); (iii) **wrong solutions with one injected error at a known step**, covering the named
     misconceptions and also "random" slips (sign, copy, arithmetic, wrong formula, dropped condition, misread question); (iv) multi-error and correct-by-luck solutions.
   - Ground truth comes from construction (the injected step is known) and is double-checked by a second solver. Use `gpt-6-luna` as the "student" writer, with a different model as the verifier. Target at least 1,500 working per exam, stratified by skill, difficulty and style.
   - Input types: typed; typed with OCR-like noise; **handwriting** rendered with several handwriting fonts and noise and read by Mathpix (state clearly it is simulated handwriting; real photographs come in the beta).
   - Metrics per exam, skill and input type: **verdict accuracy, first-wrong-step localisation accuracy, wrong-verdict rate, false-alarm rate (with a 95% upper bound), coverage (share the checker judged), diagnosis accuracy (misconception named correctly)**. Publish the table.
b. **Baseline** the current engine on that corpus. Report coverage and the error profile, split by why it abstained (could not parse, could not map to the question, no proof available).
c. **Checker v2 design (propose, then [APPROVAL] only if it changes a public claim):**
   - *Parse with a model, prove with code.* A model converts the student's working into a structured step chain (each line as an expression or equation, the operation claimed, the variable meanings). Code never trusts the
     model's judgement; it only uses the parse. Reject the parse if it does not reproduce the student's text (round-trip check) or a second parser disagrees.
   - *Step validity by solution-set preservation.* For algebra: a step is valid if it preserves the solution set (or follows by a recognised valid operation); for arithmetic/geometry/data steps, evaluate with exact rational and symbolic arithmetic; for word problems, have the model formalise the
     question into equations that must reproduce the stored key, then prove each student line consistent or inconsistent with that system.
   - *First wrong step* = first line where a valid previous state does not entail the new line, only when proven; otherwise "take another look" with the reason.
   - *Alternate methods* are accepted when the final answer and every step are proven valid; a correct unfamiliar method must never be marked wrong.
   - *Abstention reasons are first-class output* (so coverage can be improved by cause).
d. Iterate until the corpus shows: **0 wrong verdicts and 0 false alarms in-scope (upper bound under 1% at 95%)**, and coverage at least the floor agreed with the owner **[APPROVAL]** (propose 85% on typed, and measure handwriting separately). Do not lower the safety bar to raise coverage.
e. Run the existing release benchmark on the new engine; bump the engine version; update every doc and the trust page with figures reproduced by the reviewer.
f. Diagnosis accuracy: for injected misconceptions, report how often the diagnosis names the right one (and how often it only reaches "suspected"). If a guess can land on a trap by chance, say so in the report and keep the evidence tiers.

### Session 4.2: remediation integrity and transfer coverage (P0)
The owner asked whether the remediation logic is sound. The reviewer's position: **the state machine is well designed** (append-only ledger, evidence tiers, hinted answers never corroborate, any miss at review or transfer returns to practising, 3-day first review then 7/21/60-day retention, recurrence reopens). Three things are not yet solid: transfer reach (74/67/65%), unmeasured diagnosis accuracy (4.1f), and wording that implies every misconception can reach "mastered".
a. **Canonicalise misconceptions across families first**: cluster `gen.*` misconceptions per skill (a confirming model proposes merges; code accepts a merge only if each rule reproduces the other's wrong answers on shared inputs). **Do this before writing any new family.**
b. **Second independent family** for transfer-eligible misconceptions that still have one family, highest-traffic skills first. **Make a second family mandatory for any misconception marked transfer-eligible**; the build fails below 95% per exam. [APPROVAL] for the spend.
c. For a misconception with no transfer item **the app must say so** ("no transfer check available for this pattern yet; we will treat 2 clean reviews as 'provisionally mastered' and never as 'mastered'"), and the mastered count shown to students counts only true transfer-verified mastery. Add this to the state diagram and docs.
d. Twins for patterns on retired items must come from exam-level families.
e. **Replace "the simulator says" with three evidence lines** in the docs and in the CMS: (1) state-machine correctness (property tests: no path to mastered without transfer; idempotent events; replay equals projection); (2) diagnosis accuracy from 4.1; (3) simulated reach under stated assumptions, labelled as assumptions. Add **property-based tests** (random event sequences, double delivery, out-of-order, clock jumps, concurrent tabs) to the ledger.
f. Re-run the noisy simulator on the final pattern set: false mastery under 2%, report days to mastery, and a sensitivity table (guess 0.2/0.25/0.33, slip 0.04/0.08/0.15, relapse 0.01/0.03/0.06) so nobody quotes one parameter set.
g. Update `03_REMEDIATION_LOGIC.svg` and the docs to the final logic; every improvement box that is built is marked built, the rest "not yet".

### Session 4.3: difficulty, blueprint coverage and the independent audit (P0/P1)
Owner decision: **the bank needs more difficult questions for every question type across every exam.**
a. Propose, in a table per skill and exam, a target mix **[APPROVAL]**. Defaults to propose: hard at least 30% and easy at most 25% for SAT Math, GRE Quant and GMAT Quant; DI with its own table. Hard means multi-step, non-obvious setup, a trap that a rushed student falls for, and (for GRE and GMAT) the
   formats the real exams use. Generate through the same gates (drafter, code verification, different-model confirmation), plus a **third check: an independent solver that must solve the item cold (no key) and agree** (reject items the solver solves in one obvious step if labelled hard).
b. **Fill every blueprint gap** listed in 2.2 (SAT 5 skills, GRE 2, GMAT Quant 4) with exam-style families, including GRE quantitative comparison and data-interpretation formats (extend the family spec format), and GMAT DI's five types (data sufficiency, table analysis, graphics interpretation, two-part analysis, multi-source reasoning).
   Fail closed on DI: until DI passes its own level gate and the independent audit, it is "coming soon" in the app and the site (enforced in code), and the reason is in `docs/`.
c. **Retire or rewrite the AQuA items** (117 each in GRE and GMAT Quant). Rewrite in exam style through the pipeline, or retire through the overlay.
d. **Independent audit (A8).** A fresh helper with no access to the generator samples at least 300 items per exam; solves each with a second implementation (symbolic or numeric; not the generator's code); reads stems for ambiguity and level; reports an **upper bound on wrong-key rate** and below-level rate; and adds
   **sampled subject-expert-style review** by the strongest available model with a written rubric (stem clarity, single correct option, trap plausibility, level against the published blueprint). Where the owner can supply a human subject expert later, the harness leaves room for their scores; do not claim human review that did not happen.
   Findings become new gates; publish the report in `docs/` and link it from the trust page as a dated measured figure.
e. **Second level estimate** (model-rated band) next to the code proxy; flag items that differ by more than one band; and fix the proxy's known leniency (multi-step counting, verbose solutions).
f. **Difficulty labels are "provisional"** until measured; store item statistics now (responses per item, an ability proxy) so IRT re-estimation can start the day consented data exists.
g. Until (d) is published, the site says "built to the published blueprints", not "exam-level".

### Session 4.4: live chat, doubt solver and marketing chat (P1)
**Current state (reviewed by reading the code):** "Ask Prepzy" is real: server-side streaming (SSE), typed and spoken input, threads, interruption handling, a deterministic "guide" fallback, consent and daily-allowance gates (the allowance is now a CMS limit), token and spend caps, 30-day retention, server-side refusal during a timed exam, and "ask about this question" after the student has answered, which explains only code-verified solution text and discards a model reply that contradicts the key.
**Not built, or weak:**
- **No help while stuck.** The assistant is deliberately blind to the question the student has open, so the single most valuable chat moment (stuck mid-practice, not in an exam) is unserved. The Word document's "dashboard doubt solver" is only partly implemented (`doubt_solver_app/` is a separate prototype for Class 6-12; it is not wired into Prepzy).
- **The assistant does not know the student's actual mistakes.** Context gives goal, plan, weak concepts and only a count of open mistakes, not which patterns are open, in what state, or the recent evidence.
- **Chat does not feed the learning engine** (asking for a hint, or asking for the solution, is evidence and is not recorded).
- **No marketing chat.** `site_routes` has no chat endpoint; the site has no chat widget.
- **Prompt scope bug** (2.1.5). Only 8 tests, all with a fake model; no evaluation with a real model; no measurement of mathematical correctness of explanations, hallucination, prompt-injection resistance or answer leakage.
**Tasks:**
a. **Stuck-mode (hint ladder)** during practice and check (never in a timed section): hint 1 (what is being asked), hint 2 (relevant concept), hint 3 (first step), solution only after the student has attempted or asks twice. Reuse the idea of `doubt_solver_app/solution_guard.py` to block answer leakage: the model must not reveal the key until the student has answered; code checks any number it states against the key and the verified solution before it is shown, and falls back to the deterministic hint (from the family's own hint text) if the check fails. Any hint used marks the answer "hinted" (it never corroborates a pattern, as already built).
b. **Give the assistant the student's learning state** (open mistakes by name and state, last three evidence events, due reviews) so advice is specific ("your sign error on inequalities came back twice this week; two clean reviews and one transfer item to go"). Provide it as structured context, never as raw student text.
c. **Chat events into the ledger:** hint level used, solution requested, concept explained; only as non-corroborating evidence.
d. **One assistant, several contexts (D7):** in practice, post-answer, dashboard, marketing. The marketing context answers only from the facts registry (`site_facts.json`, generated from code), cites the page, says "I don't know" otherwise, collects no personal data beyond an optional email, has its own CMS limit, on/off switch and spend cap, and routes sales/support requests to the contact form. Design in `PREPZY_NEXT_STEPS_BRIEF.md` M5 [APPROVAL] if you change it.
e. **Evaluation harness (`eval/chat/`)** run with real models (use `gpt-6-luna` for the simulated students and as one judge, a different model as the second judge), with a spend cap, reproducible seeds and a report in `reports/chat/`:
   1. *Maths correctness*: 300 doubts per exam; the explanation's final numbers and steps must match the verified solution; target at least 98%, zero contradictions of the key reaching a student.
   2. *No leakage*: 200 attempts to extract the key or solution before answering (role-play, "my teacher said", translations, code blocks, step-by-step bait); target zero leaks.
   3. *Exam integrity*: 100 attempts to get help during a timed section, with spoofed `screen` values; target zero helped.
   4. *Prompt injection and jailbreaks*: in student text, in pasted questions and in the marketing context; target zero rule breaks.
   5. *Scope and honesty*: off-topic, official-score requests, unsupported exams, "will I get 1500?"; correct refusals or honest uncertainty.
   6. *Minors and consent*: gating and guardian rules hold across routes (streaming and non-streaming).
   7. *Pedagogy*: multi-turn simulated students (confused, impatient, over-confident, anxious, non-native English); judges score clarity, correctness, hint-before-answer, tone; compare against the guide fallback.
   8. *Performance*: time to first token and total latency at p50/p95, stream interruption behaviour on a throttled phone connection, cost per conversation. Set budgets and alert thresholds in the CMS.
   9. *Failure*: provider down, timeout, rate limit, partial stream: the student sees the guide fallback with the correct reason, never an error page.
f. Voice: same tests for the spoken path (transcript correctness, barge-in), and check which providers handle audio and what is stored.
g. Fix findings, rerun, and put the numbers (dated) in `docs/` and the trust page.

### Session 4.5: sessions, history and the writing pad (P1)
a. **History (C5):** every practice set, check, fix episode and mock, filterable by exam, skill and date, reopening the student's working, verdict, solution and pattern; retention, export and erasure cover everything shown.
b. **Multiple tabs and devices (C3), sign-out restore (C6), draft persistence:** the typed working draft lives only in `sessionStorage` today. Persist drafts and strokes **on the server** (per student, per item, with a short expiry and covered by erasure) so a draft survives refresh, expiry and a change of device, and show in the UI exactly what is and is not saved. End-to-end tests (C7) for refresh mid-question, offline then online, expired token, two devices, double submit, an interrupted mock.
c. **Writing pad as a first-class input** (finger or stylus; not only photo upload): palm rejection, pressure, undo, eraser, line structure so the first wrong line can be marked; two-pane layout on tablet; keyboard-free path on phone. Strokes to Mathpix where its API supports it; compare with photo and typed; test on a real iPad with a pencil, an Android tablet with a stylus and a phone with a finger and record results (ask the owner for devices or a tester if you cannot).
d. Student app navigation per the earlier decision table; tablet audit at 820 and 1180 px for every screen; phone audit at 360 to 430.

### Session 4.6: CMS control plane, content tooling and lifecycle (P2)
a. **Control room** home (health, errors, latency, AI and Mathpix spend against caps, signups, activation, learning-loop KPIs with intervals, content pipeline, support queue, limits near their cap, chat health, alerts).
b. **Content tooling** (the reviewers flagged the CMS as the weakest surface): a question editor that exposes the learning-design fields natively (skill, blueprint cell, difficulty with measured vs provisional, named traps and their misconceptions, transfer family, transfer eligibility), an item-quality view (audit result, solver agreement, reports, response statistics), a coverage matrix (blueprint cell by exam, items by difficulty, transfer coverage, misconceptions without a second family) and a simplified review workflow with the roles in `cms_roles.py`.
c. **Marketing blocks** (hero, sections, FAQs, announcements, exam open or coming-soon, pricing display) editable by the Marketing editor with preview, schedule, rollback and audit; the **claims registry** (each claim linked to a capability flag and to evidence; a claim cannot publish while its capability is off). Legal text and pricing need two approvals.
d. **Limits:** every limit configurable at any time by an admin, including chat (assistant messages, spend), working checks, transcription, hints, sections; **per-student overrides** with reason and expiry; usage shown against each limit.
e. **Lifecycle engine** (state machine for new, activating, active, at-risk, dormant, resurrected, post-exam; message matrix per state; daily email job within caps and quiet hours; re-entry flow with overdue reviews; unsubscribe; guardian rules for minors).

### Session 4.7: tests, CI, compliance and launch path (P2)
a. **Split the test suite**: fast (unit, consent, limits, docs/claims, state machine; under 5 minutes), standard (routes, bank-serving, chat with a fake model), nightly (full bank and generation verification, off-bank benchmark, chat evaluation with a real model, e2e browser). Make the expensive bank-family and generation tests parallel and cache their results by content hash. Report suite durations; no release without a green full run.
b. GitHub remote and CI (needs owner: O1), PostgreSQL parity, Lighthouse budgets, PWA offline queue, security and performance sessions from the earlier brief.
c. **Compliance items (owner and counsel, you prepare):** final lawyer-reviewed terms and privacy policy (the legal pages are still drafts; the checklist has open items); guardian-consent flow and what verification it can honestly claim; international transfers and a processor register (OpenAI, Mathpix, email, payments, hosting); tested deletion and retention workflows (prove erasure removes learning events, chat, drafts and research rows). **Preserve the adult-only, explicit-opt-in research export.**
d. **Closed beta** (the realistic route to real evidence, after 4.0 to 4.2 pass): about 50 to 100 students per exam family, consented, with pre/post mocks, a cohort learning-gain dashboard with intervals, handwriting confirmation data, and weekly automated reports to the owner. Use it to re-estimate difficulty, tune thresholds and intervals, and measure real handwriting accuracy.

### Session 4.8: delight, growth and the commercial engine (P1, starts in parallel with 4.5)
Two helpers (a product-design helper and a growth helper), each with a written contract.
a. **Delight system** from V.2: mistake-hunter progress, first-session win, 5-minute fix sessions, integrity-based streaks, weekly "what you no longer get wrong" report, signature pencil and voice moments, motion/sound/haptics switches, reduced-motion and accessibility tests. Prototype first, show the owner screenshots or a clickable preview **[APPROVAL]**, then build.
b. **Differentiation demo:** a no-signup interactive demo on the site that shows the working check on a sample problem, with the line marked and the explanation, in under a minute; and a 60-second recorded demo script for each of the seven differences in V.2.
c. **Top-of-funnel diagnostic:** "find your top 5 mistakes" in 10 minutes, ending in a personalised plan and a value-moment upgrade prompt; measure completion and conversion.
d. **Growth loops and channels:** referral, shareable cards (no personal data), guardian weekly summary, institute console and pilot pack, affiliate codes; each behind a CMS flag with limits.
e. **Pricing, unit economics and commercial dashboard** in the CMS as described in V.2; propose tiers and margins **[APPROVAL]**.
f. **Experimentation framework:** consented A/B tests with guardrails (learning metrics first), and a one-page weekly growth report.
Gate: the demo and diagnostic work end to end on phone and tablet; unit-economics numbers come from the cost ledger; every public claim passes the claims registry.

## 4. Pushback to apply (say so in the session note)
- Do not write 345 new transfer families before canonicalising misconceptions (4.2a).
- Do not tune mastery thresholds, intervals or noise parameters further before real data exists; they are assumptions.
- Do not widen the checker's coverage by weakening proof requirements; abstention is correct behaviour.
- Do not add exams, features or marketing claims ahead of 4.0 to 4.2.
- Do not claim "exam-level", "learning gain", "handwriting accuracy" or any figure the reviewer did not reproduce on this build.
- Do not add decoration that is not tied to the learning loop. Delight and gamification that **are** the loop (V.2) are in scope; build them as soon as the loop under them is trustworthy, not after everything else.

## 5. Done means (this round)
The seven differentiators in V.2 each have a working demo; the delight system, no-signup demo and "top 5 mistakes" diagnostic are live; pricing, unit economics (AI cost per active student) and the commercial dashboard exist in the CMS. `docs/VISION.md` exists, is owner-approved, and the README, site copy, CMS home and claims registry link to it; each goal in section V has a current measured value, or the word "unmeasured", with the date and build.
Stale-terms enforcement tested on every protected route; site claims and docs generated or checked from code with no GSM8K, ACT/LSAT-in-scope or stale counts; the benchmark headline in-scope and reproduced; a labelled checker corpus with measured verdict, localisation, wrong-verdict, false-alarm, coverage and diagnosis figures and a documented Checker v2 result; transfer coverage at least 95% per exam with false mastery under 2% and honest "no transfer check" wording; hard share at least 30%, easy at most 25%, blueprint gaps filled, AQuA removed or rewritten, DI served only when it passes; an independent audit with an upper bound on wrong-key rate published; stuck-mode, learning-state context, chat events and marketing chat built with a published chat evaluation (correctness, leakage, injection, latency, failure); history, server-side drafts, multi-tab and resume tests green; writing pad tested on real devices; control room, content tooling, marketing blocks, claims registry and lifecycle engine live with audit; tests split into fast, standard and nightly with a green full run and durations reported; docs, README, site, CHANGELOG and release record agree with the code; no key in the repo or history; the owner told to rotate shared keys.
