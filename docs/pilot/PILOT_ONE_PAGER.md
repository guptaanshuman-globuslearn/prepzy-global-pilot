# Prepzy Global: pilot for coaching institutes

DRAFT for the owner to review (facts current for v0.19.1). Claims here are limited to what the repository
proves: the public fact sheet (`/facts`, `web/site_facts.json`) and the list of what Prepzy does not claim
(`site_content.NOT_CLAIMED`, docs/50). Prepzy is independent: it is not affiliated with or endorsed by the
College Board, ACT, ETS, GMAC, LSAC or IELTS.

## The problem
Your teachers mark the final answer, but students lose marks at a specific line of working, and a
class of 30 hides which mistakes are common and which are one-offs. Teachers cannot read every
student's working every night, so reteaching is guesswork, and fixed mistakes come back unnoticed.

## What the pilot gives you
- **First-wrong-step checks** for SAT, ACT, GRE and GMAT quantitative practice. Code, not an AI
  model, decides the verdict: a step is called wrong only when it can be proved wrong, and when
  it cannot be settled the student is told to take another look.
- **"Beat this exact mistake"** practice: a fresh verified question aimed at the student's own
  mistake, spaced review, and mastery only after new questions are answered correctly.
- **A class misconception view for teachers** (built on one model of the student across exams):
  for each concept, how many students have evidence, the class's mastery with a 95% range, and the
  commonest open misconceptions, how many students have fixed them, and how often they came back.
  Every rate shows its range. It is aggregate only: figures from fewer than 5 students are hidden,
  and no student is named. Classes smaller than 5 show nothing.
- **Roster import** from a CSV of your own student references (a name or email column, if your
  export has one, is ignored and not stored), with a dry run before anything changes.
- Practice scores and mock results are **estimates with ranges**, never official scores.

## What we measure (agreed in advance, shared with you)
- Use: active students per week, checks and practice sessions per student.
- Learning loop: mistakes found, mistakes fixed, and how often a fixed mistake returns, each with
  its 95% interval.
- Class view: whether teachers used it, and what they reteached because of it (your feedback).
- Quality: any wrong verdicts you report, reviewed by us.
- Scores: we will show practice-estimate changes with ranges. With a small pilot, a change may be
  unclear; we will say so rather than claim an effect.

## What we ask of you
- Name one teacher lead and, if students are under 18, handle guardian consent as the agreement
  sets out.
- Send us pseudonymous student references and class codes only.
- A cohort of at least 5 students per class you want reported, for [CONFIRM: term, e.g. 4 weeks].
- Weekly 20-minute feedback call and an end-of-pilot review of the measures above.
- Agree in writing that Prepzy does not promise exam scores or outcomes.

## Honest limits
- Our accuracy figures come from a synthetic benchmark on typed working. Real photographs and
  handwriting have not been measured.
- Step-by-step checking covers the quantitative sections (SAT Math, ACT Math, GRE Quant, GMAT Quant). The
  verbal and reading sections, LSAT, IELTS and TOEFL are on-screen practice marked against stored answer keys.
- IELTS shows a raw score and no band; essays and speaking responses are not scored.
- The class view is run for you by our team for now, and is not a self-serve dashboard.
- We have no published results from institutes yet, and make no claim about score improvement.

## Terms
Fees, term, data roles and exit are in the pilot agreement (template: `PILOT_AGREEMENT_TEMPLATE.md`).
Contact: [CONFIRM: pilot contact name and email].
