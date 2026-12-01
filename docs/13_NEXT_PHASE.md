# 13 · MVP, product-market fit and the next phase

> Historical record (v2 (0.2), 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## 1. The MVP

**Who:** students preparing for SAT, ACT and GMAT who practise on paper and self-study, plus
the parents who pay. India first, through Prepzy's existing channels, but priced and built for
the US, the Gulf and East Asia from day one. Second buyer: coaching institutes that want
verified checking inside their own app (white label).

**The job:** "Show me exactly where my working went wrong, without making me type it, and be
right." The alternatives are a tutor (expensive, slow), a chatbot (free, but it guesses), or
the answer key (says only right or wrong).

**The MVP is what this repo runs today, plus a handwriting reader:**

| In the MVP | Why |
|---|---|
| SAT Math | Largest volume (2M+ takers in the class of 2025); global; strong India growth |
| GMAT Quant + Data Sufficiency | Highest willingness to pay; LLMs weakest here (ESTBOOK); DS decidable by code, which is a unique feature |
| ACT Math | Same skills as SAT; nearly free to add; US reach |
| GRE Quant | Kept, but in maintenance: volume fell to about 206,000 tests in 2024/25 |
| Photo → check → explanation → speed coaching → mistake notebook → walkthrough | The complete loop a student pays for |
| Published accuracy page per exam area | The trust promise, and the marketing |

Not in the MVP: verbal sections, TOEFL and IELTS (section 4), accounts and payments (use
Prepzy's), more than the 5 cartridges.

## 2. How we will know it fits (product-market fit tests)

Run with 200–500 real students across two exams for 6 weeks.

| Signal | Target | Why it matters |
|---|---|---|
| "How would you feel if you could no longer use this?" → very disappointed | ≥ 40% | Standard PMF threshold |
| Checks per active student per week | ≥ 10 | It became part of practice, not a novelty |
| Week-4 retention of students who did ≥ 5 checks in week 1 | ≥ 35% | Habit |
| Verdicts disputed by students and upheld on review | < 1% | The USP holds in the real world |
| "Take another look" share of incorrect verdicts | Measure; aim to fall every month | The mistake library is working |
| Paid conversion after free tier (India / US) | ≥ 4% / ≥ 6% | Willingness to pay |
| White-label pilots signed | 3 institutes | B2B demand |

Pricing hypotheses to test: India ₹499–999/month or ₹2,999 per prep cycle; US $12–19/month;
white label per check or per seat, with the benchmark as the SLA.

## 3. Exam roadmap

| Tier | Exams | Status | Why |
|---|---|---|---|
| 1 · MVP | SAT Math, GMAT Quant, GMAT DS, ACT Math | **Built** | Volume (SAT/ACT), willingness to pay (GMAT), code-decidable DS |
| 1b | GRE Quant | **Built**, maintenance only | Falling volume; keep for completeness |
| 2 · Next | AP Calculus AB/BC, AP Precalculus | Next phase | About 447,000 Calculus AB+BC students in 2025; free-response is handwritten and scored by steps, so the checker is the product |
| 2 · Next | IB Maths AA/AI, Cambridge IGCSE/A-Level Maths | Next phase | International, high-fee schools, method marks on handwritten work |
| 2 · Next | CBSE Class 10/12 Maths, JEE Main numericals | Next phase | Prepzy's home market; v1 engine already handled CBSE, and its examiner-marking module (removed from this cut) can return |
| 2 · Next | GMAT Data Insights beyond DS (table analysis, two-part, graphics) | Next phase | Same "model reads, code computes" pattern: extract the table, compute in code |
| 3 · Not now | TOEFL, IELTS | Separate product, if ever | No maths working to prove; on objective items models are already near human level (ESTBOOK); writing scores cannot be proven; IELTS India went fully computer-based in September 2026 with volumes down sharply |

## 4. Why not TOEFL and IELTS (inside this product)

The USP is "never call a correct step wrong, with proof". Language tests have no steps to
prove. Reading and listening answers are objective, so any app can mark them, and writing and
speaking scores are judgements, not proofs. Incumbents are strong: ETS's own prep, IDP's IELTS
app, Duolingo. If GlobusLearn wants this market, build a separate product that applies the
same discipline: calibrate rubric scores against human-marked scripts and publish the error
band. Do not dilute this product's promise with it.

## 5. Next-phase instructions (for the engineer)

Each phase ends with code, a findings note in the style of FINDINGS.md, and a short demo.

### Phase A · Real-script benchmark (2–3 weeks)
1. Collect 300+ real handwritten scripts per Tier 1 area (clean, flawed, shortcut), with
   consent and parental consent for minors. Label: lines, first wrong line, misconception, skill.
2. Save as JSONL in the `benchmark.load_cases` format; run `tools benchmark --cases`.
3. Report every area against its gate. Done when every area has n ≥ 300 clean cases, or is
   explicitly marked "not shipped".

### Phase B · Handwriting reader and calibration (3–4 weeks)
1. Implement `PhotoReader` (docs/06) with a vision model on no-retention terms.
2. Measure reading accuracy per line on the Phase A photos.
3. Set `read_confirm_threshold` and `match_threshold` with `stats.calibrate_threshold`, never
   by hand. Done when photo checks pass the same gates as typed checks.
4. Plug an `LLMExtractor` into off-bank checks; release off-bank verdicts only when the rule and
   LLM extractions agree, or code verifies the LLM's alone. Measure off-bank as its own slice.

### Phase C · Remediation loop (3 weeks)
1. Wire `POST /doubt-solver/v3/from-check` into the app's "Get step-by-step help" button.
2. Seed the walkthrough with the misconception's `drill` prompts (`/v1/misconceptions/{id}`).
3. Feed walkthrough outcomes into `skill_profile.observe`; show "mistakes by stage".
4. Measure topic attribution and misconception attribution on Phase A data. Done when both
   have a number with a bound.

### Phase D · Content scale (ongoing, 2 weeks to start)
1. One template per remaining skill in each Tier 1 cartridge (about 30 more).
2. Add misconceptions from reviewed "look again" cases every week.
3. Adapted items only through `tools provenance`. Done when every skill has ≥ 100 items and
   its area passes the gate.

### Phase E · Tier 2 cartridges (4–6 weeks)
1. AP Calculus AB first: the engine's `calculus_steps.py` already proves derivative and
   integral steps. Start with derivatives and definite integrals.
2. Then CBSE Class 10 Maths (restore the examiner-marking module from v1.0.32), then IB/IGCSE.
3. Each new cartridge: templates, misconceptions, benchmark, gate. Same rules.

### Phase F · Launch (2 weeks)
1. Public accuracy page, generated from `reports/*.json`.
2. White-label pilot with 3 institutes (`whitelabel/`).
3. PMF survey and the section 2 metrics on a dashboard.

## 6. Risks

| Risk | Mitigation |
|---|---|
| Handwriting reading errors become false alarms | Read confidence gates; "confirm reading" verdict; calibrated thresholds (Phase B) |
| Free AI from Google, OpenAI and Khan makes "check my work" a commodity | Compete on proof and published accuracy, the mistake library and speed coaching, not on generic explanation |
| Content IP | Templates first; provenance gate; no recalled items (docs/11) |
| Student data (minors, international) | No-retention vendors; HMAC-keyed profiles; erasure endpoint; consent flows from the host app; check COPPA, GDPR and India's DPDP Act before each market launch |
| GRE and GMAT volumes falling | SAT/ACT and Tier 2 school exams carry the volume; GMAT carries the price |
