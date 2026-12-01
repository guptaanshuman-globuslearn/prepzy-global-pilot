# 56 · Ship-readiness review (v0.22.1-dev, 14 Nov 2026)

What Prepzy Global is, what it covers today and next, what the whole-repository review found and fixed, what
every screen looked like, where the patent position stands against the R&D brief, and what still blocks a
launch. Measured accuracy is in [55](55_CHECKER_REVIEW.md); the transcription design is in
[54](54_MATH_TRANSCRIPTION.md).

## 1. The vision (unchanged, and what every change was checked against)

> Photograph or type your working. Code finds the first step it can prove wrong, never calls a correct step
> wrong, and then makes you beat that exact mistake on a fresh question.

Seven exams, one loop: **find the mistake (proven) → name it → beat it on fresh questions → check it stays
fixed.** Code decides keys, verdicts and scores. Models read, explain and converse. Every estimate carries its
range. Nothing is guessed when a model, a budget or consent is missing.

The R&D brief (13 Nov) widens the *reading* side: keep the student's evidence, keep uncertainty explicit and
never let a model repair the student's work. This build follows it for mathematics and does not expand into
physics, chemistry, biology, statistics or economics. Those stay on the roadmap until each passes its own
benchmark.

## 2. Exams: covered now, and what we can cover next

### Covered now (measured from the code and question banks, not from marketing copy)

| Exam | Sections in the app | Live questions | Check my working (proof-based) | Section tests | Full-length test | Writing | Speaking | Score shown |
|---|---|---|---|---|---|---|---|---|
| **SAT** | Math; Reading and Writing | 2,309 + 204 | **Math** | Math modules 1–2 (routed); R&W modules 1–2 | Yes: both sections, routed module 2, the 10-minute break | — (no SAT essay) | — | 400–1600 practice estimate with range |
| **ACT** | Math; English and Reading; Science | 802 + 150 + 165 | **Math** | Math | Yes | ACT Writing workspace (checklist, no score) | — | 1–36 composite estimate with range |
| **GRE** | Quant; Verbal | 1,714 + 171 | **Quant** | Quant and Verbal (2 sections each) | Yes (Verbal and Quant) | Analyze an Issue (checklist, no score) | — | 130–170 per section, with range |
| **GMAT** (Focus) | Quant; Data Insights; Verbal | 757 + 338 + 125 | **Quant** | Quant, DI, Verbal | Yes (you choose the section order) | — (none on the exam) | — | 205–805 with range |
| **LSAT** | Logical Reasoning; Reading Comprehension | 592 | — (verbal reasoning) | Logical Reasoning 1–2 | Yes | Argumentative Writing (checklist) | — | 120–180 with range |
| **IELTS** | Listening; Reading (Academic and General Training) | 212 | — | — | Listening; Academic Reading; GT Reading (raw score out of 40) | Task 1 and Task 2 (checklist) | Cue cards, Parts 1–3, on the device | Raw score only (no band, by design) |
| **TOEFL iBT** | Reading; Listening; Build a Sentence | 180 | — | — | Reading, Listening, Writing practice forms | Build a Sentence | Listen and Repeat; Take an Interview, on the device | Raw counts only (no band until calibrated) |

**Thin banks.** GMAT Verbal (125), ACT English and Reading (150), ACT Science (165), TOEFL (180), SAT Reading
and Writing (204) and IELTS (212) are enough for practice and one or two full tests, not for months of study.
They are the main content gap before paid launch. The open quantitative banks hold 993 (GMAT Quant), 1,832 (GRE Quant) and 2,296 (SAT Math) items on 18 Nov 2026 (`load_all`, after the Round 3 retirement and the seed generation; the 17 Nov figures were 913 and 1,712 for GMAT and GRE Quant).

### What we can cover next, ranked by fit with the vision and the work involved

| Candidate | Fit | Work | Why |
|---|---|---|---|
| **PSAT/NMSQT and PSAT 8/9** | Very high | Small | Same format and engine as the SAT; a cartridge and the score scale |
| **GMAT Data Insights working check** | High | Medium | DI is arithmetic and algebra over tables; the checker already proves arithmetic, it needs table-value extraction |
| **ACT Science calculations** | Medium | Medium | Only the computational items fit the proof-based check |
| **Indian aptitude exams: CAT Quant, GMAT-style MBA entrances, CUET maths** | High (same loop, home market) | Medium | Quantitative working fits the engine as is; needs original banks and score scales |
| **Duolingo English Test, PTE Academic** | Medium | Large | Practice and timers only; no proof-based check; scoring would need calibration that we refuse to fake |
| Physics, chemistry, statistics (brief section 3) | Later | Very large | Per the rules: not before each passes its own recognition and checking benchmark |

## 3. Whole-repository consistency review

**Method.** Code and documents were compared mechanically wherever possible: versions, migrations, exam lists
across the server, app, site and docs, bank sizes, environment variables against the configuration registry,
route classifications, error codes and limits. Every student-app route and the public and staff pages were
then screenshot (section 4). Findings were fixed where the fix was certain.

| # | Finding | Status |
|---|---|---|
| 1 | Version said `0.19.2rc1` (code), `0.19.x` (README, docs/00) and `0.22.0-dev` (CHANGELOG) | **Fixed:** `0.22.1-dev` everywhere; release record regenerated with a fresh benchmark |
| 2 | Migrations "0001 to 0013" in README, docs/00, docs/02 and docs/42; 0014 exists | **Fixed** |
| 3 | docs/00 did not list docs/54, 55, the invention log or this review | **Fixed** |
| 4 | Every environment variable the code reads is in `config.py` | Verified: no undocumented variables |
| 5 | Bank size claim "about 7,700 items" | Verified: 7,719 loaded at the time (historical). Live count 16 Nov 2026: 8,134 via `load_all` after the automatic review and its hardened re-audit (docs/58 §4) |
| 6 | Proof-based checking on exactly SAT Math, ACT Math, GRE Quant and GMAT Quant: same in server, app, site and README | Verified |
| 7 | Mathpix request returned whole pages as one line | **Fixed** in v0.22.1 (docs/55 §7) |
| 8 | Degree signs and units made correct work "proven" wrong | **Fixed** in v0.22.1 (docs/55 R1–R5) |
| 9 | A browser that mistyped a page address got raw JSON instead of the 404 page | **Fixed:** HTML 404 for browser page requests; API paths still answer JSON |
| 10 | Exam name differs: "TOEFL iBT" (server, site) and "TOEFL English" (app picker) | Kept: the picker names the bank, the site names the exam. Note for copy review |
| 11 | Old photo flow (4 photos, 8 MB each, text only) and new transcription (10 files, 15 MB, originals kept) both exist | Intended: the new flow is behind `PREPZY_TRANSCRIPTION_V2` until the real-photo pilot |

## 4. Every screen and state

**Method.** 197 screenshots: 14 student-app routes for a populated SAT account (phone, desktop and dark), new
SAT, LSAT and IELTS accounts (empty states), the photo review and the check result, the sign-up and sign-in
pages, 11 public pages and the staff sign-in pages. Each was checked for console errors and horizontal scroll:
0 of each after the fixes.

**Fixed in this build:**

| Screen | Problem | Fix |
|---|---|---|
| Photo review | Raw LaTeX shown to students (`x = \frac{25}{3}`) | Readable maths (`x = 25/3`, `x²`, `π`, `≤`, `√`); the stored reading is unchanged |
| Check result | Internal labels shown (`after_error`, `ok`, `unchecked`) | "after the mistake", "proven", "not checked", "take another look" |
| Check | "Type working" and "Photo working" looked identical, so the chosen mode was not visible | Selected mode filled, the other outlined, with `aria-pressed` |
| Home, Plan, Progress, Skills | "1 questions", "1 answers" | One plural rule everywhere |
| Plan | "Where you are: 1000" shown before a single answer | "Not measured yet" and the baseline button; skills not yet practised say "Not started yet" instead of a 50% prior |
| Check, Passes | "999999 of 1000000", "1000000 mock a day" on unlimited deployments | "No daily limit", "unlimited" |
| Every screen | Toasts stacked: "Compare each line…" stayed on top of "Check complete." | A new message replaces the last one (errors stay until dismissed) |
| Home | "Check my working" offered twice (toolkit card and "Do this next") | Once, in the exam toolkit |
| Mock exams (SAT, ACT, GRE, LSAT) | "for the GMAT you choose the section order" on every exam | Shown on GMAT only |

**Done in the second pass (same day):**

| Recommendation | What was built |
|---|---|
| Today has one primary action | One "Next" card chosen in order: finish setup → the mistake you are fixing → the 12-question baseline → a quick adaptive set. Then the exam toolkit, then a quiet "More to do" list. "Worth the most points" lives in My plan |
| Photo-first check | The check page asks "How will you show your working?" (Type / Photo or PDF / Write on screen). For photos and writing, the working comes first and the question is optional when picked from the bank |
| Ask button covers text on phones | It hides while the keyboard is up and on the writing pad |
| Connect the scratchpad | "Write on screen": finger, stylus or mouse, pages, undo, clear. The raw strokes are kept unchanged as an original beside the rendered pages (docs/54 §3a) |
| Operator page looked like a different product | Uses the app's palette and button shape |
| Discard kept the upload for 30 days | Discard now asks to confirm, then deletes the pages, readings and versions immediately |
| Messages | Every error code has a student-facing title and message; new codes for transcription (`upload_rejected` shows the server's own reason, `lines_need_you`, `version_changed`); size-limit message no longer quotes the old 4-photo limit; tone kept consistent (no contractions, says what was and was not counted) |
| CMS for testing | `PREPZY_CMS_DEV_LOGIN=1` shows one-click sign-in per role on /cms (no password or 2FA); refused in production at start-up and per request. All 14 CMS screens checked for admin (desktop and phone) and writer: no console errors, no sideways scroll. Dashboard and empty lists made calmer |
| Marketing site | Document pages had no side margin on phones; fixed. The site describes the released product only (the transcription flow is behind a flag, so it is not advertised yet), and quotes the last released benchmark (v0.19, identical to today's run) |
| Flaky tests | The two intermittent browser tests were test problems, not product bugs: OpenCV's QR detector (now zxing-cpp) and a read before the panel refreshed |
| Lint | `ruff check src tests scripts` passes with the CI version (0.17.4); the closures and fixture imports it flagged are fixed or documented |

## 5. Accuracy (summary of docs/55)

| | Result |
|---|---|
| Reading, two readers (Mathpix + gpt-6-luna, low effort), synthetic handwriting-style pages | 0 wrong lines accepted without asking, over 683 lines in three runs. The student confirms about 1 line in 25 on clean pages and 1 in 4 on very poor photos |
| End to end, photo → confirmation → checker | Same verdicts as perfect reading (72 of 76 pages on every set) |
| Checker, independent 50-case probe | 48 of 50 as expected, 0 false proofs (was 44, with 1 false proof) |
| Synthetic release benchmark | Unchanged in every column; 0 wrong verdicts and 0 false alarms |

**Not yet measured:** real students' handwriting. This is the launch gate for photo checking (section 7).

## 6. Patent position against the R&D brief

This is an engineering mapping for counsel, not a patentability opinion. Nothing here asserts novelty.

| Brief concept (§12.4) | What exists in code | Evidence | Gap |
|---|---|---|---|
| A. Reversible evidence provenance | Original bytes and SHA-256; page views with a recorded transform; each line's box mapped back to original pixels through the inverse EXIF orientation, or to PDF points; the anchor's provenance (measured / model-estimated / none) | 8-orientation round-trip test | Line level, not token level; no stroke IDs until Prepzy Ink is connected |
| B. Cross-modal candidate reconciliation | **Cross-recogniser** reconciliation (IL-6): a vision model and a measuring OCR read the same page; a line is accepted only on textual agreement; disagreement becomes a local question showing both readings; positions come only from the measuring reader | 0% vs 2.6–7.4% silent acceptance of misreadings (docs/55 §7) | Not yet image + ink (cross-*modal*) |
| C. Consequence-aware abstention | Not built | — | Using the checker to decide whether a reading needs confirming would conflict with the rule that uncertain readings never count as verified. Discuss with counsel before building |
| D. Non-corrective interpretation | Literal readings, candidates, versions and structures are separate tables; versions are append-only; expression trees are interpretation only; the checker receives a signed hand-off and cannot write back (IL-2, IL-3); a verifier proof that contradicts a key-verified answer on the same line is held (IL-7) | Tests listed in the invention log | — |
| E. Heterogeneous scientific-work graph | Not built (maths only, by rule) | — | Out of scope for now |

**The strongest candidates to take to counsel, in order:** IL-6 (agreement gate with a measured technical
effect), IL-7 (answer-consistency hold, measured), and the provenance chain (A) once ink strokes are added.

**Disclosure control (brief §12.6).** Do not describe IL-6 or IL-7 in detail on the public site, in posts,
demos or investor decks until counsel has advised. The current site describes the product only at the level
of "we check what you confirm". Record the human contributors and dates in `docs/invention-log.md` (left
blank for you to complete).

## 7. What blocks launch, and the checklist

**Blocking for photo checking (keep `PREPZY_TRANSCRIPTION_V2` off until done):**

1. A consented real-photo pilot: 100–300 pages from real students, ground truth typed by a teacher.
   `scripts/handwriting_eval/` runs it unchanged. Ship only if wrong lines accepted without asking stay at
   0 observed with an upper bound under 0.5%.
2. Counsel review of the privacy text for keeping originals 30 days (`[COUNSEL TO VERIFY]` on the privacy
   page), and of the vendor terms for minors (confirmed by you on 13 Nov; keep the record).

**Blocking for a paid launch (all exams):**

3. Grow the thin verbal and English banks (section 2) through the CMS, with two-person approval.
4. Payments live-mode checklist (docs/42) and the scheduler running in production.
5. Replace the API keys pasted in chat; keep keys only in the secret store.
6. Push `main` (the v0.21 tree, option a) and the `feature/math-transcription` branch from your machine, and
   let CI run the full suite and the browser tests.

**Not blocking, high value:** PSAT (§2); a pilot of the writing pad with stylus users; growing the thin banks.
