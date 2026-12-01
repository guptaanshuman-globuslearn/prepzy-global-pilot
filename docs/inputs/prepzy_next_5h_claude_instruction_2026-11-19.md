# Prepzy Global — Next 5-Hour Claude Implementation Cycle

**Date:** 19 November 2026  
**Target:** One focused five-hour implementation session  
**Product:** Prepzy Global student web app and pilot-readiness work  
**Primary objective:** Make it effortless for a student to think, scribble, type, and organise their working while solving a question — without compromising mathematical verification, student privacy, or the existing backend.

---

## 0. Important input and repository checks

The ZIP supplied for this cycle has SHA-256:

`35400bca5b0308d38d748ccaa0d7a645e341d71fb0816005e9c383052699c0a7`

This is byte-identical to the ZIP previously supplied as the 19 November 04:34 build. Do not assume it contains additional changes merely because it has a later filename/time. Confirm this against the actual working tree before editing.

The repository contains some handover documents that may be stale or inconsistent with later owner decisions. Before implementation:

1. Inspect `git status`, branch, commit, worktrees, untracked files and diffs. Preserve all work.
2. Read `docs/HANDOVER_FABLE.md`, `docs/OWNER_DECISIONS.md`, `docs/70_NEXT_BUILD_BRIEF.md`, `docs/65_TRANSCRIPTION_PILOT.md`, `docs/65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md`, `docs/08_API_AND_WEB.md`, and the relevant student-app code.
3. Reconcile contradictions in `NEXT_SESSION_PROMPT.md` and other handover material against the latest owner decisions and code. Do not blindly follow stale statements about which exams are live or which features are enabled.
4. Record the actual starting commit, dirty files, enabled flags, test baseline and app/API state in a short `reports/next_cycle_20261119/baseline.md`.
5. Do not spend the session re-reading huge files. Search to the relevant functions and inspect only the necessary ranges.

If this ZIP is the only source and there is no usable Git history/remote, work locally and return a complete patch/bundle. Do not guess the canonical remote or push to an unverified destination.

---

## 1. Owner's product direction

Prepzy should feel like a calm, welcoming study desk — not a form that asks students to enter data in the correct order.

A student should be able to:

- Start with a thought, a rough calculation, a diagram, or a question.
- Scribble naturally with a finger, stylus, mouse or trackpad.
- Type equations, partial thoughts, explanations or questions in ordinary language.
- Switch between handwriting and typing without losing anything.
- Keep rough thoughts separate from the mathematical steps they explicitly ask Prepzy to check.
- Return to the same question and find their unsent work still there, within the clearly disclosed storage limits.
- Decide deliberately what to submit to the checker, what to keep as a private note, and what to discard.

This should make Prepzy feel more like paper plus a helpful study companion, and less like a sequence of rigid input forms.

### Product decision: build a contextual "Thinking space", not a generic notes product

Implement one reusable, question-aware **Thinking space** that can be opened from the active question/practice flow and from **Check my working**. Do not add a large standalone notes application, folders, tags, sharing, collaboration, or a new top-level navigation destination in this cycle.

The student should not have to decide whether they are "in the notes app" or "in the checker" before they can begin thinking. Start with a question and let them work naturally.

### The Thinking space should provide

1. **Write** — a paper-like canvas for finger, stylus, mouse and trackpad input.
2. **Type** — a comfortable free-form text area for thoughts, equations and explanations.
3. **Both** — a way to have the writing surface and text area available together on larger screens; on phones, stack them or provide a simple switch without losing content.
4. **Private thought / note** — an optional short free-form note such as "I think I should isolate x first". This is not automatically mathematical working and must never be sent to the checker as a line to verify.
5. **Working to check** — a clearly separate, deliberate submission area. Only content the student explicitly places here and submits may go to the existing checker. Preserve the existing checker contract and input validation.
6. **Draft status** — a quiet indicator such as "Saved on this device for this session" or "Not saved yet". Never imply cloud sync or permanent saving unless it is actually implemented and tested.

Do not over-design this. The goal is lower friction, not a complicated document editor.

---

## 2. Non-negotiable guardrails

1. Retain the existing FastAPI/PostgreSQL architecture. Do not rewrite to Node/MySQL.
2. Do not start Flutter in this cycle. Improve and validate the responsive web/PWA experience first.
3. Do not enable `checker_v2`, `transcription_v2`, Mathpix, the tutor trial, or other currently disabled AI features.
4. Do not turn on OCR or handwriting recognition merely to make the pad appear functional. Raw handwriting must not be silently interpreted, corrected or submitted to the checker.
5. Preserve the principle: code decides correctness. The checker may abstain. Never loosen a safeguard to raise coverage.
6. No student work may be sent to an external model/provider without the required consent and guardian gate. The new Thinking space must not call an AI provider.
7. No anonymous pre-signup tracking.
8. Do not add new student-data tables unless genuinely essential. If any are added, the change must include migration, erasure, retention, export, guardian-gate and audit tests. Prefer to avoid schema changes in this cycle.
9. Do not put secrets, tokens, student text, notes, raw ink, or personally identifiable information into logs, test snapshots, URLs or reports.
10. No new exams, question-bank generation, English/verbal/DI content expansion, vector database, billing changes, leaderboards or unrelated feature work.
11. Do not delete or overwrite existing user/developer work. Do not force-push or rewrite history.
12. No paid AWS provisioning, DNS changes, production secret rotation, model spend or external vendor setup without owner approval.

---

## 3. Five-hour execution plan

This is a hard five-hour budget. Work in the order below. Do not silently expand scope. If a phase is blocked or takes longer than its allocation, record the blocker, make a safe decision, and move on.

### Phase 0 — Baseline and safe start (0:00–0:20)

- Complete the repository/input checks in section 0.
- Confirm the supplied archive is a duplicate and identify the real starting working tree.
- Confirm current student-visible feature flags and exam availability from runtime/configuration, not stale documentation.
- Run the smallest smoke/targeted test set needed to establish the baseline.
- Save `reports/next_cycle_20261119/baseline.md`.

**Exit condition:** a known starting state and no risk of overwriting uncommitted work.

### Phase 1 — Fix the highest-impact pilot-reporting defect (0:20–0:55)

Inspect the current abstention reporting implementation and its prior fixes.

The report must distinguish:

- **Line-level result:** proved correct, proved wrong, not checked, or line-level abstention.
- **Check-level outcome:** correct, incorrect, or needs review / cannot determine.

A check-level abstention must be counted when the student receives a "cannot prove / needs review" outcome, even if some individual lines were proved. Do not calculate the student-facing abstention rate solely from line counts.

Requirements:

- Use explicit denominators and numerators.
- Report the number of checks and the number of lines separately.
- Include exam, input type and reporting window where available.
- Avoid double-counting retries of the same logical submission.
- Add regression tests for mixed outcomes, all-lines-verified cases, no-line-found cases, and retries.
- Inspect the prior baseline funnel event fix. Verify that the full fixture journey records each expected event exactly once; do not assume the previous targeted tests prove the whole journey.

If these defects are already fixed in the actual starting tree, verify them with tests and move the time to the student UX phase. Do not rewrite working code just to create a diff.

**Exit condition:** student-facing check outcomes and line-level evidence cannot be confused in the reports.

### Phase 2 — Implement the student Thinking space (0:55–2:55)

This is the principal product deliverable of this cycle.

#### 2.1 Entry points and flow

- Add a contextual **Thinking space** / **Open scratchpad** affordance to the active question or practice flow and `Check my working`.
- Keep the question visible while the student works.
- Avoid sending the student to a separate generic notes product or cluttering the main navigation.
- On a question, keep the primary action clear: solve, think, then optionally check working.
- Make the space discoverable without a tutorial. Use short, human wording, not internal technical terminology.

#### 2.2 Write surface

Reuse the existing `prepzy-ink-1` stroke representation and drawing code where sound. Do not create a second incompatible ink format.

Implement or improve:

- Large, paper-like, responsive writing canvas.
- Finger, stylus, mouse and trackpad pointer input.
- Correct pointer capture and touch scrolling behaviour.
- Pressure sensitivity where the device provides it; graceful fallback where it does not.
- Undo and redo.
- Pen and eraser tools.
- Clear current page with confirmation.
- Add, switch and remove pages safely (respect sensible page limits).
- Preserve the drawing when the user switches between Write, Type and Both.
- Redraw accurately on resize, rotation, zoom/layout changes and device-pixel-ratio changes.
- No accidental page scroll while drawing; no stuck strokes after pointer cancellation or app/tab interruption.

Do not spend time implementing advanced infinite canvas, shape recognition, handwriting OCR, equation recognition, palm rejection claims that cannot be tested, or pressure calibration for every device.

#### 2.3 Type surface

- Provide a welcoming, generous text area with a placeholder such as "Write what you're thinking…".
- Allow ordinary language, equations, rough steps and questions. Do not force every thought into a strict one-step-per-line format.
- Keep the existing structured **Working to check** field separate where the checker requires it.
- Let the student deliberately copy or move typed content into **Working to check**. Never automatically submit the thought/note field.
- Preserve typed text when switching modes or navigating within the active question.

#### 2.4 Mixed mode

- On tablet/desktop, make Write and Type usable together where the viewport permits.
- On mobile, use a simple Write / Type switch or stacked layout. Preserve both contents when switching.
- Avoid tiny side-by-side panes on phones.
- Keep the question and the student's work easy to reference. A split screen must not make either unreadable.

#### 2.5 Saving and privacy

For this cycle, prefer a session-scoped local draft unless the repository already provides a proven, authorised server-side draft API.

- Drafts must be scoped by the authenticated account/session and question/context, not just one global key.
- Handle storage quota errors and private browsing gracefully.
- Restore the draft after refresh and normal in-app navigation in the same browser session.
- Clear the active draft after explicit discard or a successful submission, according to clear user-facing wording.
- Clear account-scoped draft data on sign-out where appropriate.
- Do not claim that drafts sync across devices, survive browser-session closure, or are backed up to the cloud.
- Label the current behaviour honestly, e.g. "Saved on this device for this session".
- Do not upload raw strokes or private thoughts in the background.
- Do not add a research-consent use for notes or drawings.

If durable cross-session/server storage is not already available and safe, document it as a later requirement rather than introducing an unsafe shortcut.

#### 2.6 Relationship to mathematical checking

Keep three things visually and technically separate:

1. **Private thoughts** — optional free-form notes, not checked and not sent to AI.
2. **Scratchpad ink** — local drawing, not automatically read or checked in this cycle.
3. **Working to check** — the explicit typed/confirmed mathematical text submitted to the existing checker.

Show a clear, concise explanation when necessary: "Prepzy checks only the working you choose to submit. Handwriting on this pad is not automatically read yet."

If a student wants their handwritten working checked, do not pretend this happens when Transcription V2 is off. Offer the current supported route: type/confirm the mathematical steps, or use an already-approved input path if the account and flags genuinely permit it.

The new Thinking space must never bypass the existing transcription feature flag, consent gate, preview/confirmation flow, checker API, attempt accounting, or server-owned verdict logic.

#### 2.7 UX quality

- Use plain language: "Write", "Type", "Both", "Add a thought", "Working to check", "Clear page", "Undo", "Redo".
- Avoid labels such as `ink`, `transcription`, `OCR`, `sessionStorage`, `cannot_prove` or internal model terminology in student-facing UI.
- Keep the primary check action visually clear and avoid competing buttons.
- Do not cover the canvas or text field with the floating tutor/Ask control or bottom navigation.
- On mobile, ensure the keyboard does not obscure the active writing or typing surface or its save/submit controls.
- Make drawing and typing equally easy to discover; do not force students into a modal.
- Respect light/dark themes, reduced motion, keyboard navigation, screen readers, contrast and minimum 44px touch targets.
- Provide a typed alternative for the canvas; canvas controls must be keyboard reachable and named.
- Do not add gamification, streak pressure or distracting animation.

**Exit condition:** a student can open a question, freely write and type thoughts, switch between them without losing work, explicitly select working to check, and see that private thoughts/ink were not submitted or interpreted.

### Phase 3 — Integration and focused tests (2:55–3:45)

Add or update automated tests for:

- Write, Type and Both mode switching without data loss.
- Draft separation across two questions and two accounts/sessions.
- Draft restoration after refresh and normal in-app navigation.
- Explicit discard and post-submit clearing.
- Storage unavailable/quota exceeded behaviour.
- Undo, redo, eraser, clear, page add/switch and page limit.
- Pointer input for touch, pen, mouse and pointer cancellation.
- Resize/device-pixel-ratio redraw.
- Keyboard-only operation and accessible labels.
- 360px, 390px, tablet, 1024px and 1440px layouts.
- No network/API request on mere typing or scribbling.
- Only the explicit submit action sends the intended working to the checker.
- No raw private-thought or ink content in logs, analytics or URLs.
- Feature flags and guardian gates remain unchanged.

Use browser E2E for the primary student journey, not only static HTML assertions. Capture real viewport screenshots at the supported widths; do not stitch screenshots together and call them viewport evidence.

### Phase 4 — Test, accessibility and regression (3:45–4:35)

- Run targeted JS/frontend tests first.
- Run the relevant backend tests for any API/reporting changes.
- Run accessibility checks and manual keyboard/touch walkthroughs.
- Run the full non-E2E suite once, if it fits the remaining time.
- Run the required browser E2E cases at the selected widths.
- Run `scripts/regression.sh smoke` after integration.
- Do not weaken tests, snapshots or acceptance criteria to obtain a pass.
- A timeout, skipped test or unrun browser case is not a pass. Record it explicitly.

### Phase 5 — Handoff and evidence (4:35–5:00)

Create `reports/next_cycle_20261119/` containing:

- `baseline.md`
- `implementation.md`
- `test-results.md`
- `ux-limitations.md`
- `screenshots/` with genuine viewport captures where available

Update the relevant product/API/privacy documentation. Keep stale handover documents clearly marked historical or update the index so Claude and developers do not follow contradictory instructions next session.

Run secret scanning before any push. Only push if the canonical remote and intended branch are verified and the owner has authorised the push. Otherwise provide a patch or ZIP and the exact commit/branch status.

**Hard stop at five hours.** At the limit, stop feature work, save all changes, run the most important available tests, write the handoff, and list unfinished work. Do not claim completion because time expired.

---

## 4. What is explicitly out of scope for this five-hour cycle

Do not attempt these in this session:

- Flutter code or native mobile app scaffolding.
- OCR, handwriting recognition, mathematical handwriting parsing or automatic ink-to-text conversion.
- Enabling Transcription V2, Mathpix, Checker V2 or tutor trial.
- New LLM checker experiments or expensive model evaluation runs.
- AWS/ECS/RDS/S3 provisioning, DNS, SES domain setup or production deployment.
- Full S3 migration or cross-device/server-side note synchronisation.
- Full labeller/adjudicator console or gold-set database implementation.
- New exams, content generation, verbal/English, GMAT DI expansion or seed generation.
- Refactoring the entire 439 KB app into multiple files.
- New top-level generic notes product, folders, tags, sharing or collaboration.
- Pricing, subscriptions, payments, plans or commercial changes.

These are separate milestones. The five-hour cycle must deliver a well-tested student experience, not shallow stubs for all of them.

---

## 5. Pilot-facing limits that must be stated honestly

Prepare concise student-facing and moderator-facing wording. Do not overpromise.

### What students can do in this build

- Type mathematical working and submit it to the currently enabled checker.
- Use the Thinking space to jot down private thoughts and rough notes.
- Scribble locally on the writing pad with supported pointer devices.
- Switch between writing and typing without losing the current in-session draft, if the relevant tests pass.

### What students must not be led to believe

- Handwriting on the Thinking space is automatically read or mathematically checked. It is not, unless a separately approved and enabled transcription path is genuinely available to that student.
- Every check will identify the first incorrect line. The checker may identify an error without locating its exact line, or may be unable to prove a verdict.
- A model suggestion is a mathematically verified result. Only the existing verified checker result may be labelled as proven.
- Notes are permanently saved, backed up or synchronised across devices when they are only stored in the current browser session.
- Prepzy has demonstrated score improvement or learning gains before a real-student outcome study supports that claim.

### Suggested short student wording

"Use this space to think in your own way. Write, type, sketch or make a note as you solve. Your private thoughts and sketches are not checked automatically. When you are ready, choose the mathematical steps you want Prepzy to check. Prepzy may sometimes be unable to prove a result or pinpoint the exact line."

Only use the draft-saving sentence if it matches the actual implementation: "Your draft is saved on this device for this session." If storage is unavailable, show "This draft is only on this page and may be lost if you leave." Do not imply cloud storage.

---

## 6. Product design principles — use judgement, do not implement everything literally

1. **Make starting effortless.** The student should be able to start writing or typing immediately. Avoid asking for title, folder, note type or other metadata before they can think.
2. **Context beats navigation.** The scratchpad belongs beside the current question. Do not create a separate notes destination unless user testing demonstrates a real need.
3. **Rough work is welcome.** The student should not feel that every mark must be a polished answer.
4. **Separate thought from proof.** Private notes, scribbles and mathematical claims are different data. Only explicitly submitted working reaches the checker.
5. **Never lose work silently.** Give a visible save state and graceful recovery; be honest about the storage scope.
6. **One primary action at a time.** The question, thinking space and explicit check action should have a clear hierarchy.
7. **Responsive by design.** Phones get a simple stacked or switched layout; tablets get a generous writing canvas; desktop can show the question beside the work area.
8. **No cosmetic-only result.** A new toolbar is not complete unless drawing, switching, saving, restoring, discarding and checking all work.
9. **No accidental AI.** Typing or drawing must not trigger an AI request. A private thought must not be included in a tutor prompt or analytics event without a separate explicit action and consent.
10. **Validate with people.** After this cycle, test the interaction with a small number of students. Observe whether they know where to start, whether they naturally mix writing and typing, and whether they understand what is and is not checked.

---

## 7. Required final response from Claude

At the end of the cycle, provide a concise but complete Markdown handoff with these headings:

1. **What changed** — files/modules and user-visible behaviours.
2. **What is genuinely complete** — only items implemented and tested.
3. **What is partially implemented** — exact missing behaviour.
4. **Test evidence** — command, pass/fail/skip/timeout, duration, environment and browser widths.
5. **Student UX walkthrough** — exact steps from opening a question to writing, typing, saving, switching and submitting working.
6. **Privacy and data behaviour** — what is local, what is uploaded, what is sent to AI, what is logged, and when data is cleared.
7. **Known limitations** — student-facing limitations and internal engineering limitations.
8. **Pilot readiness** — what a real student can safely use today and what remains blocked.
9. **Owner decisions needed** — only decisions that genuinely block work.
10. **Next three priorities** — ranked, with realistic effort estimates.
11. **Repository handoff** — branch, commit, dirty files, worktrees, remote/push status and output bundle path.

Do not report a feature as done merely because a component exists. Demonstrate the whole path and cite the tests or screenshots that prove it.

---

## 8. Definition of success

This five-hour cycle is successful if a student can open a maths question and immediately feel that Prepzy gives them room to think:

- They can scribble, type or use both.
- Their work survives mode switches and ordinary in-app navigation.
- They can distinguish private thoughts from mathematical working they choose to submit.
- Their writing is not silently interpreted, corrected, uploaded or sent to an AI service.
- The checker receives only explicitly submitted working and retains all existing safeguards.
- The interface is clear and usable on phone, tablet and desktop.
- The implementation is backed by real interaction tests and honest limitations.

**Do not optimise for lines of code, number of controls, number of features or the appearance of a finished product. Optimise for a student feeling comfortable enough to start thinking — and being able to trust what Prepzy does with that work.**
