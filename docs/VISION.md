# Prepzy vision, goals and non-goals

> **Wording from the Round 4 brief, 17 Nov 2026, Owner-approved wording, signed off by the owner on 17 Nov 2026** (`docs/inputs/PREPZY_ROUND4_BRIEF.md`, sections "V. Vision,
> goals and non-goals" and "V.2 Commercial ambition and how Prepzy stands apart", copied verbatim; owner decision D17 in
> [OWNER_DECISIONS.md](OWNER_DECISIONS.md)). The only change is the **Today** column of the goals table: each cell is a
> value measured from build 0.22.1-dev on 17 Nov 2026, with the file or function it comes from, or the word "unmeasured"
> The owner signed this off on 17 Nov 2026 (D17). Two lines below are the brief's own words and are kept
> verbatim even where the build has since moved: "Open scope now: SAT Math, GRE Quant, GMAT Quant and GMAT Data
> Insights" (owner decision D15 later closed Data Insights until it passes its level gate and the audit), and the
> "Today" figures quoted in the brief's text (replaced in the table by values measured on this build). The current
> release benchmark: 11 of 20 in-scope slices pass; 9 fail on abstention (`reports/v022_round3_benchmark.md`).
> "In-scope" means the open exams in `catalog.LIVE` (SAT Math, GRE Quant, GMAT Quant; GMAT Data Insights is coming soon under D15 until it passes its level gate and the audit). The README,
> the site's "about" and "how it works" copy and the claims registry follow this document; where they conflict, this
> document wins.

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
| Trust in verdicts | wrong-verdict and false-alarm rate on the labelled checker corpus, 95% upper bound | unmeasured on unfamiliar work (17 Nov 2026); synthetic benchmark only: 0 wrong verdicts and 0 false alarms in all 20 in-scope slices, 95% upper bound at most 0.41% and 0.99% per slice (`reports/v022_round3_benchmark.json`) | 0 observed, upper bound under 1%, in-scope |
| Usefulness of the checker | coverage: share of submitted working it can judge, by exam and input type | typed, synthetic, off-bank abstention by in-scope slice (17 Nov 2026, `reports/v022_round3_benchmark.json`): SAT Math 5.4% to 60.1%, GRE Quant 57.4% to 75.5%, GMAT Quant 28.9% to 66.9%, GMAT DI (data sufficiency only) 0.0%; 11 of 20 in-scope slices pass the 15% gate; handwriting unmeasured | typed at least 85% (proposed); handwriting measured separately |
| Right diagnosis | share of injected misconceptions named correctly | unmeasured on unfamiliar work (17 Nov 2026); synthetic seeded misconceptions named correctly (`misconception` in `reports/v022_round3_benchmark.json`): 99.97% to 100% on bank slices, 0% to 32.6% off bank | set after the first measurement; report with intervals |
| Real remediation | share of diagnosable patterns that can reach transfer-verified mastery | 17 Nov 2026, `learning_metrics.transfer_coverage` on `load_all`, which now agrees exactly with the perfect-learner simulator (`scripts/simulate_learners.py`): SAT Math 80 of 156 (51.3%), GRE Quant 92 of 207 (44.4%), GMAT Quant 31 of 133 (23.3%). Every gap but 2 is a model-proposed `gen.*` misconception that has only one family; for the hand-written misconception library the figures are SAT 80 of 80, GRE 92 of 94, GMAT 31 of 31. The 74%, 67% and 65% in the brief were measured before a family-id fix (Round 3 review) and are superseded. The noisy-learner simulator measures the state machine, not learning | at least 95% per exam |
| Exam-level content | independent audit: wrong-key upper bound; below-level rate; hard share | independent audit unmeasured (17 Nov 2026); level proxy below exam level, distinct-operations measure `level-2026-11-17.1` (`reports/level_audit/summary.json`): SAT Math 529 of 2,296 (23.0%), GRE Quant 221 of 1,712 (12.9%), GMAT Quant 30 of 913 (3.3%), GMAT DI 252 of 338 (74.6%); hard / easy by difficulty label (`load_all`): SAT Math 14.0% / 47.7%, GRE Quant 18.9% / 46.6%, GMAT Quant 15.8% / 43.6%, GMAT DI 30.5% / 30.8% | wrong-key upper bound published; hard at least 30%, easy at most 25% |
| Students actually improve | pre/post mock gain with intervals, consented cohort | unmeasured (17 Nov 2026): no real-student data | measured in the closed beta; no gain is claimed until then |
| Stickiness | activation, week-1 and week-4 return, mistakes reaching mastered per active student | unmeasured (17 Nov 2026) | baselines from beta, targets set then |
| Seamless experience | task completion on phone, tablet, laptop; sessions resumed after interruption; writing-pad accuracy | unmeasured (17 Nov 2026) | tested on real devices; resume tests green |
| Operability | time for the team to change copy, limits, content and exam status without a developer | unmeasured (17 Nov 2026) | all of these from the CMS with audit and rollback |
| Safety and compliance | stale-terms enforced; erasure proven; minors gated | unmeasured (17 Nov 2026) | enforced and tested; counsel-signed legal text |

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
