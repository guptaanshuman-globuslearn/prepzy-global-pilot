# Prepzy Global – Round 5 completion brief (next build)

## Goal
Finish Round 5. The student-app journey is largely built and merged (one continuous baseline, first win,
Today next action, My Learning, upgrade decision, funnel events, CMS commercial view). Three things stop
Round 5 from being complete: the acceptance corrections below, the marketing front door that is not yet
wired into the generated site, and the fact that no real student has used any of it. This build ends when a
real student can go from the public site to a first fixed mistake, and we can measure what happens.
UI/UX work comes first; supporting work is at the end.

## Read first
docs/61_ROUND5_CONTRACT.md, docs/62_ROUND5_JOURNEY_MAP.md, docs/63_DEMO_PRIVACY.md, docs/64_TUTOR_TRIAL.md,
docs/66_FUNNEL_AND_CONVERSION.md, docs/OWNER_DECISIONS.md, docs/VISION.md, CHANGELOG.md (top entries),
reports/round5/preview/ (demo pack and standalone preview), reports/round5/funnel_baseline.json.
Marketing HTML is generated (scripts/build_site.py, src/prepzy_check/site_content.py): edit the generator and
the claims registry, never the output HTML.

## Guardrails (unchanged)
- Open sections only: SAT Math, GRE Quant, GMAT Quant. GMAT Data Insights stays "coming soon" (D15).
  No new exams, video platform, leaderboards or social features.
- Do not rebuild the diagnostic, Today page, learner model or CMS. Do not change checker correctness rules,
  mastery definitions or evidence integrity. Code decides verdicts; the checker may abstain.
- Checker V2, Transcription V2, Mathpix and the free tutor trial stay OFF until their evaluation and rollout
  requirements are met and the owner switches them on.
- Never advertise Checker V2, Transcription V2, handwriting repair, photo-check allowances or full mocks as
  generally available while flagged or eligibility-dependent.
- No internal terms or file paths in public or student copy ("Checker V2", "Transcription V2", engine versions,
  docs/ paths, "synthetic benchmark, v0.22.1-dev"). Detail lives on a "How we verify" page.
- Practice estimates are never official scores; the estimate needs 20 evidence checks.
- Any new student table: erasure, retention, export, migration, guardian-gate tests.
- Privacy: no anonymous behavioural tracking before signup without an explicitly approved privacy design.

## Design principles
Calm, intelligent, encouraging, trustworthy, personal. One purple plus the red pen; the pen circle is the
brand motif (loader, dividers, focus rings, the "first wrong line"). Hierarchy like Linear, conversational
clarity like Claude, structure like Notion; copy none of them. Motion 150–250 ms, transform and opacity only,
no confetti, no sound, no raw-count streaks; every animation has a static end state under
prefers-reduced-motion. Plain student language. 360–1440 px, light and dark, keyboard and screen reader,
tap targets at least 44 px, mobile and tablet as first-class.

---

## Part 0 – Acceptance blockers (OpenAI final corrections; complete first)
Round 5 counts as complete only when the full first-use experience works end to end, including the correct
pricing and payment-eligibility decision.

1. **One pricing decision everywhere.** Replace the `/v1/plans` call in onboarding `welcomePass()` with
   `/v1/upgrade/decision`. The onboarding purchase screen uses exactly the same region, feature-flag,
   account-eligibility and payment-readiness logic as the main pricing page. Never show an active purchase
   action when payment is unavailable. Add a test matrix: region x feature flags x account eligibility x
   payment available/unavailable, for both onboarding and the pricing page.
2. **Demo pack in the build, failing closed.** Move the verified pack to `web/site/demo_pack.json` as part of
   the generated site build (the demo-attempt code already reads that path; the folder does not exist yet).
   The demo-attempt API fails closed (clear error, nothing written) when the pack is missing. Add a
   production-build test that every accepted demo sample ID belongs to the generated pack. Until this is done,
   no public page may claim the demo is live. This work does not wait for landing-page design approval.
3. **Honest all-correct first five.** If the first five answers are all correct, show a provisional result
   saying no clear weakness has been identified yet and that further questions will give a broader picture.
   Do not manufacture weaknesses. Add the symmetric case for a mostly wrong first five: honest and calm, no
   alarming labels, no misconception named from one answer. Test both.
4. **Server-authoritative onboarding.** Audit every client-side `onb` localStorage write. The server is the
   single source of truth; on conflict the server wins. List which keys remain as UI-only conveniences. Test
   with cleared storage and with a second device.
5. **My Learning on mobile.** Show the three highest-priority patterns first, with "See all history" to
   inspect the full list and evidence.
6. **Flags stay off.** Checker V2, Transcription V2, Mathpix and the free tutor trial remain disabled.
7. **Privacy.** "Demo start" and "demo complete" are recorded only after signup and consent via the demo
   hand-off, not as anonymous pre-signup events, unless the owner approves a privacy design.
8. **Full verification.** Run the full test suite and the browser E2E suite on CI (our CI notes say workers
   crash on memory, so use the configured stages). Report actual results and durations per stage. Do not
   claim acceptance from focused tests, and do not dismiss failures as flaky without evidence.

Deliverables for Part 0: screenshots of final desktop and mobile onboarding, Today, pricing and the demo
journey, and a written list of remaining limitations.

---

## Part 1 – Marketing site and demo (prototype first, then ship)
Principle: the page is the product; a visitor should understand it by using it in 60 seconds, without signing up.

1. **Wire the demo into the site generator** from the existing demo pack. Samples stay recorded,
   code-verified results; no live model.
2. **Hero demo behaviour.** Load with the working unmarked and a "Check my working" button. Animate line by
   line ticks, then the pen draws the circle. Optional "Which line is wrong? Tap it" before the reveal. Three
   tabs (SAT, GRE, GMAT); more samples behind a small menu; explanation panel only after the check; one
   "can't prove this one" sample. Reduce hero density and use the empty space under the left column.
3. **Fix the claims.** The hero line "Type your working, photograph it, or write it with a finger or stylus"
   and similar text (FAQ, step illustrations, pricing block) must describe only what is generally available.
   Audit every public sentence against the claims registry and flags; show photo and handwriting as Limited
   or Coming.
4. **Demo to app hand-off.** "Save this as my first attempt" calls the existing demo-attempt endpoint after
   consent and carries into onboarding so the student is not tested again. View Transitions with a fallback.
5. **Scroll story.** One sticky card that transforms across five stages with the same worked example
   (attempt, first wrong step, named mistake, fresh twin, delayed review and transfer). Remove the dead
   vertical gaps and the truncated first card.
6. **Differences.** Four headline differences (never confidently wrong, reads your own working, closes the
   loop, remembers); the rest as a short list. One plain sentence each with Live / Limited / Coming labels.
7. **Honest proof and "How we verify".** Cut the "can't do yet" section to about three short points with a
   "details" link. Create a How-we-verify page for benchmark detail, engine versions and counts.
8. **CTAs and pricing.** Primary "Check my own working" (signup); "Replay" secondary; sticky bottom CTA on
   mobile. The pricing block leads with "Pay once, no auto-renewal", shows the free tier clearly and reads from
   the same flags as the app.
9. **Performance and SEO.** Core Web Vitals no worse than today; no heavy animation libraries; prerendered
   content; structured data still valid. Verify pen-red contrast in dark mode.
10. **Prototype approval.** Deliver a clickable preview and screenshots (360, 390, 430, 768, 1024, 1440; light
    and dark) for owner approval before the generator change ships.

## Part 2 – App polish for real students
1. **Abstain moment.** Confirm that when the checker cannot judge a line, the student sees a useful next step
   (confirm the line, try a similar question, ask the tutor), never a dead end. Fix any gap.
2. **First-session audit on a phone.** Walk onboarding to first win at 360 and 390 px. List every extra tap,
   scroll and wait; remove or shorten the worst three. Target: first honest insight within 5 minutes.
3. **Resume behaviour.** A baseline left at any question resumes at that question after a reload; Today and
   My Plan show "finish your baseline (N left)", never a new assessment.
4. **Accessibility pass.** Keyboard order, focus rings (pen motif), screen-reader labels on ticks and circles,
   reduced-motion equivalents.
5. **Copy pass.** Remove remaining jargon in student screens; one sentence per priority skill; no unsupported
   score language.

## Part 3 – Student-test readiness (build the kit; do not run the sessions)
1. **Test script and consent.** One moderated-session guide for SAT, GRE and GMAT students. Tasks: understand
   the offer, onboard unaided, find the next action, understand a wrong step, repair it, find history, explain
   free vs paid. Questions on trust and willingness to pay. Consent and minors rule (guardian approval under 18).
2. **Observation metrics.** Per session: time to first insight, completion of the first repair, where they
   hesitated, whether they can explain what they struggle with and what to do next. Link to the ten funnel
   events already built.
3. **Abstention report.** For real student sessions with consent, show the share of typed lines the checker
   proved wrong, proved right or abstained on, split by exam and by bank vs off-bank question. Report only;
   do not change the checker.
4. **Threshold template.** A one-page sheet the owner fills in before testing: target first-fix completion,
   day-7 return and willingness to pay.

## Part 4 – Hygiene and budget
1. Set up a Git remote and make CI green on the main feature branch; the bundles are currently the only backup.
2. Merge remaining Round 5 helper branches or close them; list what each WIP snapshot branch still holds.
3. **Content freeze:** no new seed generation, English-section or new-exam work in this build. Report current
   OpenAI spend against D12 (US$400) from the spend ledgers before any further generation.
4. Add the changelog entry and update docs/62 status for the wired marketing flow.

---

## Done means
- Part 0 complete, with full-suite and browser E2E results and durations attached.
- A visitor can try the demo on the public site, sign up, and land in onboarding with the demo attempt carried
  over, without repeating a diagnostic; onboarding shows the same pricing decision as the pricing page.
- Every public claim matches actual flags; a claims-versus-flags check passes.
- Screenshots at 360, 390, 430, 768, 1024 and 1440 (light and dark) for the marketing site, onboarding,
  baseline, first win, Today and pricing; browser E2E results at those widths.
- Lighthouse and Core Web Vitals comparison against the current site.
- The student-test kit and abstention report exist and run on fixture data.
- Git remote configured, CI green, spend report attached, unresolved issues listed.

## Owner decisions needed
1. Approve the landing prototype before it ships.
2. Fill in success thresholds for the student tests.
3. Beachhead audience for the first sessions (GRE/GMAT first, SAT secondary, or all three).
4. First traffic channels, and whether to keep the content freeze for four weeks.
5. Whether to switch on the tutor trial after reviewing the real-model evaluation.

## Deferred / non-goals
Handwriting repair on the pad, server drafts and cross-device, a separate timed-practice mode, leaderboards,
video platform, new exams, English-section work, splitting the large app.html, enabling Checker V2 or
Transcription V2, anonymous pre-signup tracking.

## Questions for OpenAI
1. Is the order right: acceptance blockers, then the front door and test readiness, before any further
   checker or content work?
2. Anything missing from the student-test kit or the abstention report?
3. Any claim on the current public site you would pull before the rebuild?
