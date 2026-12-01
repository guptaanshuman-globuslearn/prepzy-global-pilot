# Prepzy Global: 19 Nov 2026 cycle, OVERRIDE and additions

**Read `prepzy_next_5h_claude_instruction_2026-11-19.md` (call it v1) and this file. Where they conflict, THIS FILE WINS.**
Everything in v1 that is not changed here stays: section 0 repository checks, the Phase 1 abstention-reporting fix, the guardrails
that are not listed below, the Thinking-space principles (private thought is never checked, nothing is sent to a provider without
consent, honest save wording) and the handoff format in v1 section 7.

## 1. What the owner wants, in the owner's words, made testable

"All handwriting and all questions should be correct and shown the right way." Interpreted as three requirements. Each has a
measurable bar below. "Best effort" does not count; a bar is either met with evidence, or the item is reported as NOT MET with the exact
failing cases. Nothing is "done" without a test, a number or a screenshot.

1. **Every question a student sees is correct.** Stem, options, key, solution and the key-to-option mapping are right, including after any option shuffle.
2. **Every question is shown the right way.** Maths typeset properly, tables, charts and figures present and readable, nothing clipped, nothing raw, on phone, tablet and laptop, light and dark.
3. **Handwriting works end to end.** A student writes with a finger, stylus or mouse (or photographs paper); Prepzy reads it; the student sees what was read and confirms or fixes it; only then is it checked. A misread must never become a wrong verdict.

## 2. Changes to v1 (owner decisions, recorded now)

- **v1 guardrail 3 and 4, section 2.6 and section 4 are replaced.** Transcription V2 and Mathpix **are to be turned on**, staged, for the pilot (this is the owner's standing decision from the first review: "we can turn on handwriting transcription"). They stay behind the existing flag, consent and guardian gate, preview-and-confirm flow, automatic pause and attempt accounting. Do not bypass any of these. Raw handwriting is still never silently interpreted or submitted: it is read only after the student asks to check it, shown to them as text, and submitted only when they confirm.
- **Still off, and still out of scope:** `checker_v2`, the tutor trial, Flutter, AWS, billing, new exams, new content generation beyond fixes, any change to legal text.
- **Time order changes.** The owner's priorities are correctness, display and handwriting. The Thinking space is reduced to its essentials (Phase 5). **If time runs short, cut Phase 5, never Phases 2 to 4.**
- Handwriting recognition by a model is allowed only in the existing, consented transcription path (Mathpix and the approved model). The Thinking space itself still calls no provider.
- Mathpix and OpenAI keys come from the environment only. Never write a key to a file, log, screenshot or report. Spend for this cycle is owner-approved (section 7, decision 1); follow the estimate-first rule there.

## 3. No-excuses protocol (applies to every phase)

- Do not report "partially done", "works in principle", "needs more time" or "out of scope" for Phases 2 to 4 without: (a) the exact failing cases, (b) what you tried, (c) the specific decision or resource you need. Then continue with the next item.
- A blocker is solved, worked around safely, or put to the owner **once, in a batch, with a recommendation**. It is not a reason to stop.
- Every claim in the handoff carries a command, count, file path or screenshot. A figure the fresh reviewer (below) did not reproduce is not reported as fact.
- **Use helper agents in parallel** with written contracts (files owned, files not to touch, acceptance test): one on question correctness, one on display, one on handwriting, one on the Thinking space, and a **fresh reviewer who did not see the work** and re-runs everything at the end. Different helpers must not edit the same file.
- Do not weaken a test, a threshold or an acceptance criterion to pass. A skipped, timed-out or unrun check is recorded as NOT RUN.
- Be honest about a limit that no engineering can remove (for example: no system can guarantee a 100% reading of any handwriting). The requirement is that a misread is **caught by the student's confirmation step and never silently judged**, and that the measured rates are published.

## 4. Revised five-hour plan

| Phase | Time | Work |
|---|---|---|
| 0 | 0:00 to 0:20 | v1 section 0 baseline; confirm flags from runtime; get owner answers in section 7; start helpers |
| 1 | 0:20 to 0:45 | v1 Phase 1, abstention reporting (check-level vs line-level), only if still broken |
| 2 | 0:45 to 2:00 | **Question correctness** (section 5) |
| 3 | 1:00 to 2:30 | **Question display** (section 6), in parallel with Phase 2 by a separate helper |
| 4 | 2:00 to 3:45 | **Handwriting end to end** (section 7), in parallel by a third helper |
| 5 | 3:45 to 4:30 | Thinking space essentials: Write / Type / Both, local session draft, private thought separate, explicit "Working to check" (v1 sections 2.1 to 2.6 reduced to these) |
| 6 | 4:30 to 5:00 | Fresh-reviewer re-run, full regression, docs, handoff, secret scan. Hard stop at five hours. |

## 5. Phase 2: every question is correct

Scope: every item served in the open exams (SAT Math, GRE Quant, GMAT Quant). GMAT Data Insights stays "coming soon"; make sure the site and app say so consistently (remove any "open" claim).

a. **Serve-time guard.** An item reaches a student only if all hold: key proven by code or verified by the verifier; exactly one correct option; the distractors are all wrong by code; the displayed key equals the verified key after the option shuffle (test the shuffle mapping on every item with several seeds); the solution text's final answer equals the key. Items failing any test are quarantined (not served) and listed in a report. Fix or retire them; do not serve them.
b. **Independent solve.** An independent solver (a second implementation, symbolic or numeric, not the generator's own code) solves every open item **cold, without the key**, and agrees with the key. Disagreements go to a model judge (use `gpt-6-luna` or the approved model, a different model from the generator) and then to the quarantine list if unresolved. Report counts per exam and an upper bound on the wrong-key rate; a target of **zero known wrong keys** and a published upper bound.
c. **Ambiguity and level read.** A model reads each stem against a rubric: single reading, all needed information present, units stated, no trick wording, exam-style. Flag, then fix or retire.
d. **Report a problem.** A visible "Report a problem with this question" control (reason options plus free text; no personal data), writes to a CMS queue; **two independent reports auto-quarantine the item pending review**. Test it.
e. **Regression test** in the fast CI stage: the serve-time guard runs over the whole open bank in under a few minutes, and a new item cannot enter the bank without passing it.
f. Output: `reports/next_cycle_20261119/question_correctness.md` with counts of items checked, quarantined, retired, fixed, and the solver agreement rate per exam.

## 6. Phase 3: every question is shown the right way

a. **Maths typesetting.** Render maths with a real typesetting engine (KaTeX or MathML), self-hosted (no third-party CDN, for privacy and offline use), accessible to screen readers, correct fonts, inline and display maths, fractions, roots, exponents, absolute value, inequalities, matrices where used. Long equations scroll inside their own box on phones; the page itself must never scroll sideways.
b. **Structured content.** Tables, charts, graphs, geometry figures and multi-source data (GRE data interpretation, GMAT data) render fully with readable axes, labels and units, alt text, and a text alternative. A missing, broken or cropped figure is a defect.
c. **Options and layout.** Options are lettered correctly, tappable (at least 44 px), wrap cleanly, keep the question visible, and survive shuffle. Numeric-entry and quantitative-comparison formats display and accept input correctly. Keyboard and screen-reader order are correct.
d. **Automated display audit over every served item**, in headless Chrome, at **360, 390, 820, 1024 and 1440 px**, light and dark, all three exams: fail on any of raw LaTeX or markup visible (`\frac`, `$`, `\(`, `<`), "undefined", "NaN" or empty text; page horizontal overflow; a stem or option clipped (scrollWidth greater than clientWidth); an image or figure that fails to load or is below a readable size; contrast failures; console errors.
e. **Visual verification.** Build contact sheets of real viewport screenshots for a stratified sample of **at least 300 items per exam** (every skill, difficulty, format and figure type) and have a vision-capable model compare each rendering with the item's source data and report mismatches; a human-readable index goes in the report. Item content (not student data) may be sent to the provider for this. Fix every mismatch and re-run until clean.
f. **Student-facing display of results** is part of this phase: the checker's verdict, the highlighted line, the explanation and the follow-up question read clearly and never overflow on phone.
g. Output: `reports/next_cycle_20261119/display_audit.md` with the defect counts before and after, per exam and width, plus the screenshot index.

## 7. Phase 4: handwriting end to end

**Owner decisions received 19 Nov 2026, 12:47 IST (record them in `docs/OWNER_DECISIONS.md` as the next D-numbers; do not re-ask):**
1. **Spend: signed off.** The owner approved model and Mathpix spend for this cycle but did not state a figure. Use the existing cap and ledger rules in `docs/OWNER_DECISIONS.md`. Before the first paid call, write a one-table estimate (job, calls, cost, running total) and keep to it; if the estimate would exceed the remaining approved cap, ask the owner for one number, once, and meanwhile carry on with the free work.
2. **Minors and transcription:** no new instruction was given; the safe default stands: adults first; minors only after the guardian-consent flow is verified end to end by a test. Do not ask again unless that verification cannot be completed.
3. **Handwriting samples: use API models, not a human writer.** Generate the handwriting evaluation set with API models and rendering: handwritten-style maths pages rendered in many handwriting fonts with noise, skew, pen width, smudges and lined/blank paper, and photographs-of-paper simulations; plus image-model-generated handwritten solutions where available. Ground truth comes from the known text. Label every figure "simulated handwriting". Simulated data does not replace a real-device pass (7f stays NOT RUN until a person runs it on real devices); say so in the report.
4. **Everything else is to be done with API models and tools:** the independent solve, the ambiguity read, the visual comparison of renderings with item data, the judges, and the helper agents. Pilot scope: all three open exams (SAT Math, GRE Quant, GMAT Quant), typed and handwriting, adults first. Use `gpt-6-luna` or the approved dated models, and log the resolved model id on every call.

a. **Input.** Finger, stylus and mouse on the pad; a camera photo of paper; typed text. All produce a line-structured working: the student can see which stroke belongs to which line (the line break detection must be visible and editable: split and merge lines).
b. **Read, then confirm.** When the student chooses "Check my handwriting", the strokes or photo go through the approved path (consent and guardian gate first; Mathpix and the approved model as configured). The result is shown **as typed maths, line by line, next to the student's own writing**, with low-confidence parts marked. The student must tap "Looks right" or edit it. **Nothing is checked until they confirm.** Low confidence, an unreadable region or disagreement between two readers always routes to the student for confirmation, never to a verdict.
c. **No silent change.** Do not auto-correct the student's maths. If the read differs from what they wrote, they see exactly what will be checked.
d. **Wire it to the checker** with the existing contract: the server owns the verdict, the attempt accounting and the automatic pause. The student sees the first wrong line highlighted in their own writing where the checker can prove it, or "I can't prove this one" with the reason.
e. **Evaluation (before enabling for any student):** build a test set of handwritten working (the owner's real samples plus rendered handwriting in at least ten fonts with noise, skew and varied pen widths, plus photographed paper) with known ground truth. Report per input type: line-level transcription accuracy after normalisation, the share of lines flagged for confirmation, **wrong-verdict-caused-by-misread rate (target zero, because every misread passes through confirmation)**, time to read, and cost per check. Proposed minimum before the pilot sees it: at least 95% exact line reads on clean pen input, and every other case flagged for confirmation **[owner to confirm the bar]**. Publish the table; do not claim a figure that was not measured on this build.
f. **Real-device pass:** run the write, read, confirm, check path on a real phone, a real tablet with a stylus, and a laptop with a trackpad, and record the results with screenshots. If a physical device is not available in this session, say so as NOT RUN and list what the owner must run; do not substitute an emulator and call it done.
g. **Rollout safety:** staged flag per exam and account group, the automatic pause on error or low-confidence spikes, a CMS switch to turn it off instantly, a spend cap, and an audit log with no raw student content.
h. **Honest wording:** replace the v1 line "Handwriting on this pad is not automatically read yet" with wording that matches the enabled state, for example "Write your working. When you press Check, we read it and show you what we understood. You confirm it before it is checked." Do not show this wording for a student whose flag, age gate or consent does not permit it; show the typed route instead.

## 8. Phase 5: Thinking space, reduced

Deliver only v1 sections 2.1, 2.3, 2.4, 2.5, 2.6 and the parts of 2.2 that reuse the existing pad (Write / Type / Both, undo, redo, eraser, clear with confirmation, session-scoped local draft keyed by account and question, honest save wording, private thought never sent to the checker, explicit "Working to check"). Keep `prepzy-ink-1` as the one ink format; the same strokes feed Phase 4. Skip multi-page management and pressure tuning unless time is left.

## 9. Tests and evidence required (replaces v1 Phase 3 and 4 where they overlap)

- Fast stage: the serve-time guard over the whole open bank, the shuffle mapping, the display audit's text and layout checks, the transcription flag and consent gates, the confirm-before-check rule, reporting regressions.
- Browser E2E (real viewport screenshots, never stitched): student journey for each of the three exams at 360, 390, 820, 1024 and 1440 px: open a question, see it correctly typeset, scribble, type, switch modes, ask to check handwriting, see the read, edit it, confirm, receive the verdict, see the follow-up. Plus a stale-terms path and a sign-out path.
- Handwriting evaluation (section 7e) and question correctness (section 5) reports.
- Full non-E2E suite once, `scripts/regression.sh smoke`, secret scan. Report command, result, duration and environment; a timeout is a failure to report, not a pass.
- **Fresh reviewer** (a separate helper that never saw the work) re-runs the correctness guard, the display audit and the handwriting E2E from scratch and signs the handoff; any item it cannot reproduce is marked unverified.

## 10. Final report additions to v1 section 7

Add three headings: **Question correctness** (items checked, quarantined, retired, solver agreement, upper bound), **Question display** (defects before and after, screenshot index), **Handwriting** (accuracy table, confirmation rate, device results, what was NOT RUN). Then the v1 headings. State plainly which of the owner's three requirements is MET, PARTLY MET or NOT MET, with the evidence for each.
