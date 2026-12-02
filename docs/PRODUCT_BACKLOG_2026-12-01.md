# Prepzy Global: 2. Product Development Backlog

> Added to the repository on 1 Dec 2026. The owner asked for these suggestions to be built in the same release. Behaviour-changing items sit behind feature flags that are OFF by default, so the pilot runs as tested; items needing people or outside data (human calibration, the official PowerPrep question-type mix, a Desmos licence) are prepared and logged, not faked. Status per item: `docs/PILOT_PROGRESS.md` ("Backlog work (1 Dec)").
### Researched against the official SAT, GRE and GMAT formats, 1 December 2026 · build `20bc354`

**None of this blocks hosting.** It is the work to schedule after the pilot has produced data. It is ordered by expected effect on the core loop (mistake → first wrong line → fix → twin → remembered). The release checklist is in `Prepzy_1_Release_and_Pilot_Handoff_Checklist_2026-12-01.md`.

**How I researched.** I read the official pages where I could (ETS for GRE, GMAC for GMAT, College Board for SAT) and used prep-company pages only to fill gaps, marked **(secondary)**. I then compared the official formats with the app's mock definitions (`mocks.py`) and the question files. I did not run a wrong answer end to end or test devices.

**Corrections to my earlier master list (this file replaces it):**
- GMAT **Data Sufficiency is in Data Insights**, not Quant. Quant is Problem Solving only.
- GMAT is adaptive **question by question** in Quant and Verbal, not module by module. The module-routing I described belongs to the SAT (between modules) and the GRE (between sections).
- GMAT Quant has **no geometry** since the Focus format.

---

## 1. Official format reference and what the app does

### 1.1 Digital SAT Math
| Fact | Official or secondary | App today |
|---|---|---|
| 2 adaptive modules, 22 questions each, 35 minutes each; 20 scored + 2 unscored pretest per module | Official (College Board; spec overview) | Mock matches: 22 / 35 min, routed second module. Docs say all questions count in the mock (no pretest) |
| Adapts **between** modules, not within; can move back and forth within a module, cannot return to a finished module | Official | Mock: "free" navigation, routed module 2 (**Check** that module 1 locks after submit) |
| Questions run from easier to harder within a module | Official (College Board) | **Check** |
| Domains: Algebra 13–15, Advanced Math 13–15, Problem-Solving and Data Analysis 5–7, Geometry and Trigonometry 5–7 | Official | Mock blueprint is 14/14/6/6 of 40 (matches) |
| Multiple choice and student-produced response (about 75% / 25%) | Secondary (UWorld citing College Board) | Bank: 2,469 multiple choice, 1,415 student-produced (about 64/36). Mocks follow the blueprint, not this split. **Check** the split |
| Built-in **Desmos graphing calculator** on every Math question; as of fall 2026 students can resize it | Official | Mock offers a "Practice calculator"; **no graphing tool found** |
| **Reference sheet** of formulas available | Official (and secondary) | Mock lists a "reference" tool |
| Timer can be hidden; 5-minute alert | Official | "Hide timer" exists |
| Mark for review | Official | Exists |
| About 30% of questions in a real-world or science context | Secondary (test-ninjas) | **Check** |

**Gaps:** graphing calculator; confirm module lock and easy-to-hard ordering; confirm the pretest-question note; confirm context share.

### 1.2 GRE Quantitative Reasoning
| Fact | Official or secondary | App today |
|---|---|---|
| Whole test about 1 h 58 min; Quant is 2 sections: **12 questions in 21 min**, then **15 in 26 min** | Official (ETS) | Mock matches exactly |
| **Section-level adaptive**: section 1 average; section 2 depends on section 1 | Official | Mock: "routed" section 2 |
| Move forward and back within a section; Mark and Review; change answers within a section | Official | Free navigation and flag exist |
| **Basic on-screen calculator** | Official | Calculator tool in mock |
| Four question types: **Quantitative Comparison**, multiple choice (one answer), multiple choice (one or more answers), **numeric entry**; some in **Data Interpretation sets** | Official (ETS) | Bank formats: numeric entry 1,280; multiple choice one 1,201; Quantitative Comparison 317; multiple select 43. Sets supported in the mock (`set_id`) |
| Content: arithmetic, algebra, geometry, data analysis; no trigonometry or calculus; ETS gives no percentage mix | Official | Bank: Arithmetic 799, Algebra 828, Geometry 415, Data Analysis 799. Blueprint is an "estimate" with no shares |
| No format change found for 2026–27 (the 2026–27 Information Bulletin is dated 1 July 2026 to 30 June 2027) | Official page only confirms policies dated; I did not read the bulletin text | **Check** |

**Gaps:** the mix of question types looks skewed (45% numeric entry, 1.5% multiple select); derive the real mix from the official PowerPrep tests and set the mock blueprint from it; Quantitative Comparison set is on a separate branch; check that multi-select has exact-set keys; Data Interpretation sets should be present in mocks.

### 1.3 GMAT Quantitative Reasoning
| Fact | Official or secondary | App today |
|---|---|---|
| **21 questions, 45 minutes**, Problem Solving only, five answer options | Official (GMAC) | Mock matches |
| **No Data Sufficiency** (moved to Data Insights); **no geometry** | Secondary (Magoosh, Manhattan, GMAT Club quoting GMAC) | Bank is all multiple choice; **no geometry skills** (7 skills: percents, equations and inequalities, ratios and rates, exponents and roots, number properties, statistics, word problems) |
| **No calculator in Quant**; calculator only in Data Insights | Secondary (Kaplan, Test Ninjas citing GMAC). Not stated on the GMAC page I read | Mock: Quant has no tools; DI has calculator |
| Question-level adaptivity in Quant and Verbal | Secondary | Mock is "sequential" |
| **Question Review & Edit**: bookmark any, change up to **3 answers** per section | Official | Mock: 3 edits |
| **Choose the section order** | Official | Mock supports choosing order |
| Section scores 60–90; total 205–805 in 10-point steps; optional 10-min break | Secondary (Manhattan, Magoosh) | Mock scale 205–805 step 10 |
| **GMAT superscore** launched 12 Aug 2026 | Secondary (Kaplan; mbaschools.org) | Not relevant to the app; do not claim equivalence |
| Data Insights: 20 questions, 45 min, adaptive per Magoosh; fixed-form per one other source | Conflicting secondary sources | Closed in the pilot |

**Gaps:** confirm the three secondary facts (no calculator, adaptivity, scales) against mba.com before advertising "real format"; check statistics and probability scope against GMAC's content list; the 166 imported AQuA-RAT rows need proof they are held back (see checklist B9).

### 1.4 Three-exam summary
| | SAT Math | GRE Quant | GMAT Quant |
|---|---|---|---|
| Questions / time | 44 / 70 min (2 × 22 / 35) | 27 / 47 min (12/21 and 15/26) | 21 / 45 min |
| Adaptive | Between modules | Between sections | Per question (secondary) |
| Calculator | Desmos graphing, all questions | Basic, on screen | None |
| Reference sheet | Yes | No | No |
| Formats | Multiple choice, student-produced | QC, MC one, MC many, numeric entry, DI sets | Multiple choice, one answer |
| Review rules | Mark, free movement within module | Mark and Review, free movement within section | Bookmark, change up to 3 answers |
| Content | Algebra, Advanced Math, Data, Geometry/Trig | Arithmetic, Algebra, Geometry, Data analysis | Arithmetic and Algebra; no geometry |

---

## 2. Question-taking experience

**Already in the app:** timers (hideable), calculator, strike-out ✕, mark for review, review-edit counts, forward-only sequential mode, per-section tools, autosave of typed work and strokes.

Backlog, in order:
1. **SAT graphing tool.** Either embed Desmos under its terms or build a small plotting panel (functions, intersections). Until then label honestly (checklist B7).
2. **Math input row** above the phone keyboard: ^, √, π, fractions, ≤, ≥, with a live typeset preview ("You typed x^2 + 3 → x² + 3").
3. **Per-question time**, shown after submission: "You took 3:40; typical is about 1:30."
4. **Pacing nudges** in timed mode only: a quiet marker at half time.
5. **Answer-choice behaviour:** strike-out remembered when you return; keyboard shortcuts A–E and Enter on desktop.
6. **GRE:** numeric-entry rules (integer, decimal, fraction accepted; show what was accepted); Quantitative Comparison layout (Quantity A, Quantity B, four fixed statements); "select all that apply" with an exact-set key.
7. **GMAT:** review-and-edit screen with the bookmark list and "3 changes left" (exists; test on a phone).
8. **Accessibility:** screen-reader labels for typeset maths, keyboard-only use, dark-mode contrast, extended-time setting.
9. **Poor network:** "Your working is saved; try again."
10. **Mock results page:** score range (not one number), time per question, mistakes grouped by named mistake, "fix these three first".

---

## 3. Question quality and generation

**Exists:** large banks (served counts from the release record: SAT Math 2,363, GRE Quant 2,223, GMAT Quant 1,195), difficulty prior, content and level audits, calibration packet script, two-person approval.
**Open:** human calibration not done; 133 solution rewrites and about 7% of wrong-option notes fall back to the original wording; GMAT Data Insights weak (kept closed).

### 3.1 Gates every question should pass (build in this order)
| Gate | Check | Example |
|---|---|---|
| 1 Independent key | Two solving routes agree | GRE: "3x − 7 = 20" → both give 9 |
| 2 Blind solve | A model that never sees the key solves it; disagreement → human review (finds ambiguity) | A question readable two ways |
| 3 Distractor audit | Each wrong option is the output of a **named error path** code can reproduce | 25/3 from "added 5 instead of subtracting" |
| 4 Uniqueness | One key; multi-select exact set; numeric-entry accepted forms stated | 0.5 also accepts 1/2 |
| 5 Near-copy | Compare structure with numbers blanked | Same train problem with new names is a copy |
| 6 Difficulty vs reality | Compare prior with real attempts after 30+ | Band 3 but 92% correct → relabel |
| 7 Authenticity | Wording, units, number size, format match the exam | GMAT Quant has no geometry; GRE QC has four fixed statements |
| 8 Reading load | Cap words and set-up per band | |
| 9 Solution quality | Every line of the worked solution passes the student checker | |
| 10 Provenance | Question, key, solution, misconception note versioned together | Fixes the "133 rewrites" issue |

### 3.2 Exam-specific
- **GRE Quantitative Comparison:** for "cannot be determined", code must find two substitutions that give different outcomes. Hold the question otherwise.
- **GRE multiple select:** no other subset is also correct.
- **GRE Data Interpretation sets:** every question in a set uses only the shown data.
- **GMAT Quant:** arithmetic and algebra only; no geometry; no Data Sufficiency items in this cartridge; numbers friendly to mental math since there is no calculator.
- **SAT:** domain shares follow 35/35/15/15; graphing-friendly questions marked so the Desmos tool matters; student-produced responses accept equivalent forms.
- **Imported data (AQuA-RAT, crmq):** treat as untrusted; keys must agree with the solver and pass human approval before service.

### 3.3 Targeted generation (Question Studio)
> *Example:* "20 GRE Quant Algebra questions targeting 'moving a term across the equals sign without flipping its sign', Band 2, 30% contextual, no near-copy."

AI writes the story; code produces the key and distractors from a template where possible. Every item enters the same review (author ≠ approver) and logs prompt, model and date.

### 3.4 Human calibration
About 30 questions per exam per band; reviewers rate difficulty, authenticity, reasoning, distractors, time and skill fit; compare **model label vs automated measure vs human** (packet script exists). The GMAT reviewer (D28a) has not reported.

### 3.5 Claims
"Practice estimate, not an official score." Never claim equivalence to College Board, ETS or GMAC.

---

## 4. Chat quality (Ask Prepzy and Talk it through)

**Exists:** an evaluation harness (`eval/chat/`), tests for adversarial prompts, scope, attachments and site chat.

Rules to check against current prompts:
1. **Hint ladder:** nudge → name the idea → show the next step → full solution only on request or after the attempt is closed.
2. **Use the student's own line:** "In your line 2 you wrote 3x = 20 + 5…"
3. **Never state a correctness verdict the checker has not made.**
4. **Short** (about 120 words), typeset maths, one question back.
5. **Scope:** open exams only; redirect politely.
6. **Tone for under-18s:** encouraging, specific, no guilt.

| Student says | Better reply |
|---|---|
| "Why is 3x = 25 wrong?" | "Look at the step before: 3x + 5 = 20. What undoes the +5?" |
| "Just give me the answer." | "I can show it after one try. Want to do the first step together?" |
| "Is my answer right?" (no working) | "I'll run it through the checker. Add your working so I can show which line." |

**Evaluate:** 150–300 real or realistic messages (stuck, wrong line, asks for answer, frustrated, off-topic, injection, maths formatting). Score correct maths (by code where possible), uses the student's work, hint level, tone, length, scope, no unverified verdict. A new chat version does not go live if it scores lower than the current one.

---

## 5. Memory and personalization

**Exists:** misconception library, mistake ledger with states (practising, review due, provisionally mastered, mastered, reopened), cross-exam memory, adaptive recommendations with repair and delayed-review outcomes, concept card for every skill.

Backlog:
- Mastery with confidence, not just a percentage.
- Mistake **type**: concept gap, procedural slip, careless/reading, time pressure (changes the advice).
- Pace per skill against expected time.
- Input habit (typed, photo, pen) and friction.
- Spacing for fixed mistakes (suggested start): 1, 3, 7, 21 days; failure moves back one step and reopens.
- Student can see and reset what Prepzy remembers.

**Example Today:** "Fix 2 recurring mistakes (11 min). 1. Moving a term across the equals sign: seen 5, fixed 3, review due today (4 min). 2. Reading 'not' in the stem: seen 2 (5 min). 3. Recap yesterday's mistake (2 min)." Each card says why it was chosen; never promise a score gain.

Rules: fix recurring mistakes before new content; fast-correct skills are not drilled; shrink the plan after inactivity (no shaming); always offer a "under 10 minutes" version.

---

## 6. Tips, quick revision notes and strategy cards

**Exists:** concept cards (`concepts.py`). **Not found:** formula sheet, flashcards, per-exam strategy cards, "my revision sheet".

1. **Two-minute notes** per skill: rule, one worked example, one trap. *SAT linear equations:* "Do the same to both sides. Trap: forgetting the right side. Check: substitute back."
2. **Trap alerts** tied to named mistakes, shown after a repair.
3. **Strategy cards:** GRE QC "try a negative, zero and a fraction"; SAT "plug in an answer when the answers are numbers"; GMAT Quant "estimate and use friendly numbers; there is no calculator"; pacing tables per exam.
4. **My revision sheet:** the student's five most repeated mistakes, the rule, one example each; exportable as a PDF.
5. Flashcards from the student's own wrong lines (front: the wrong line; back: the corrected line and rule).

Rules: every worked example passes the same code checks; no score promises; each note shows reviewer and date.

---

## 7. UI and UX

**Works well:** calm style, plain copy, large tap targets, honest Live / Limited / Coming labelling, short skippable onboarding, typeset maths, four tabs plus a Check button.

| Area | Improvement |
|---|---|
| First run | The aha still follows a 12-question baseline. Try a 5-question first look; show the rest later |
| Marketing page | About 13,900 px on a phone; cut "How it works" to 3 steps; keep the recorded example |
| Empty states | Say what happens next ("No mistakes yet. When you make one, it appears here with a way to fix it.") |
| Errors | One calm message; keep the input; one retry |
| Result screen | Highlight the proven wrong line in place (student's own line or ink) with a short why |
| Handwriting | Student ink and Prepzy marks in different colours; never alter original strokes |
| Dark mode | Check red/green contrast on every screen |
| Desktop | Check a wide layout |
| Wording | One name for each concept (mistake, not mistake/error/misconception) |

---

## 8. CMS and content operations

Do not rebuild. Evolve toward Exam → Section → Content area → Skill → Concept → Misconception → Question family → Question → Evidence.
- **Coverage dashboard:** live vs needed per skill; show the gap.
- **Content-gap loop:** students repeatedly fail skill X → CMS flags thin coverage → generate targeted items → review → different approver → publish. Never auto-publish.
- Open the held-back items; render figures and maths in preview; Commercial settings and Checker V2 screens; override approvals in the database (reported done; verify).
- **Version provenance** (question → solution → answer → misconception → explanation).

---

## 9. Internal checks and monitoring

| Check | Frequency |
|---|---|
| Checker golden set (known wrong and right working): 0 wrong verdicts, 0 false alarms on the verified bank | every deploy |
| Canary question per exam | hourly |
| Content health (odd correct rate, long time, many "answer looks wrong" reports) | weekly |
| Backup restore to a scratch database plus smoke tests | weekly |
| Dependency and secret scan | weekly |

Remember the benchmark caveat: the 0 wrong verdicts / 0 false alarms results come from the team's generated wrong working on the verified bank. They show consistency there, **not** accuracy on real students. Off-bank abstention is still high (for example GRE data analysis 74%, SAT geometry/trig 60%); keep the fail-closed rule and improve verification, never weaken it.

---

## 10. Order after the pilot
1. Fix what the pilot shows (false-wrong cases, handwriting friction, drop-off points).
2. Two-minute notes, strategy cards, my revision sheet.
3. Graphing tool for SAT; GRE question-type mix from PowerPrep; GRE Quantitative Comparison and the five missing SAT skills merge.
4. Chat evaluation set and hint-ladder tuning.
5. Gates 2, 3, 5 and 10; human calibration.
6. Content-gap loop; version provenance.
7. GMAT Data Insights rebuild (still closed); Verbal sections later.

---

## Sources
Official: ETS GRE test structure and Quantitative Reasoning pages (ets.org/gre); GMAC GMAT exam overview (gmac.com); College Board SAT Suite (satsuite.collegeboard.org: Math overview, score calculation, Bluebook changes for fall 2026); College Board digital SAT specifications at a glance.
Secondary (used only where noted): Magoosh, Manhattan Prep, Kaplan, Test Ninjas, UWorld, GMAT Club, mbaschools.org.
Please confirm every "secondary" fact against mba.com and the official guides before it is advertised.
