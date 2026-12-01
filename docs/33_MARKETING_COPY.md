# 33 · Pricing and marketing copy (v0.14 web track)

> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Status: DRAFT copy. Every line is limited to claims the repo proves (RULES.md; docs/27 and
`reports/v013.json`: a synthetic benchmark on typed working; product facts read from the code at
`src/prepzy_check/billing.py`, `mocks.py`, `web/app.html`). Where a claim needs a source it is
named in brackets. Nothing here promises a score, an official-exam match or real-photo accuracy.
Prices are copied from `billing.PLANS`; if they change, change this file and rebuild the site.

## Words we never use (no evidence)
"guaranteed", "score increase / +N points", "99.9% accurate", "trusted by N students", "official
questions", "predicts your score", "AI tutor that is always right", any rating or testimonial,
"best" or "#1". Also never say photo checks are accurate on handwriting: not measured.

## 1. Positioning statement
For students preparing for SAT, ACT, GRE and GMAT maths-style sections (and the parents and
institutes who back them), Prepzy Global is the practice app that shows which line of your working
went wrong, instead of only marking the final answer. Code, not an AI model, decides the verdict;
it says "take another look" rather than guess; and it gives you a fresh verified question on the
same mistake until you get it right. [docs/27; PROMISE in `site_content.py`]

One-line: **Prepzy finds the first wrong step in your working and makes you beat that exact mistake.**

## 2. Taglines (pick one per surface)
1. Photograph your working. We find the first wrong step. (site hero)
2. Don't just see the wrong answer. See the wrong line.
3. We never call a correct step wrong. (qualify wherever space allows: "in our synthetic benchmark")
4. Beat the mistake, not just the question.
5. When we're not sure, we say so. (fail-closed)
6. Fix the habit, not the problem. (long-form only)

Safe proof line under a tagline: "0 wrong verdicts in 32 benchmark slices. Synthetic questions,
typed working; real photos not yet measured."

## 3. Value propositions by persona

### Student
- See the first wrong line in your own working, with the reason it is wrong. [checker, 4 exams]
- A fresh question built to trigger the same mistake, so you prove you fixed it. [learning loop, docs/25]
- Your skill counts as mastered only when you get new questions right. [docs/25]
- Practice and timed mocks in the real section shapes for SAT, ACT, GRE and GMAT Quant; verbal
  practice with a named trap for each wrong option. [mocks.FORMATS; docs/28]
- Start free: 15 practice questions, 3 working checks, 1 timed section a day. [billing.FREE_LIMITS]
- Honest gaps: LSAT is Logical Reasoning only (practice plus a two-section simulation), IELTS and
  TOEFL are starter banks. [exam pages; mocks.FORMATS]

### Parent
- Your child's wrong answers become a specific, named mistake to fix, not a vague "do more practice".
- Nothing renews silently: a pass is one payment for 30 or 90 days. [billing.py]
- AI features that send a student's work to an outside service need a parent or guardian's
  approval for under-18s (single-use email link, 7 days, withdrawable) and are off under 13.
  [consent.py, guardian.py, docs/34] Say plainly that email-link approval shows control of a
  mailbox, not identity, and is under legal review.
- Your child can download all their data or erase the account from Settings; photos are not stored
  and the text read from a photo is deleted within 20 minutes. [erasure.py, retention.py]
- Practice scores are estimates, never official, and we do not promise results.

### Institute (coaching centre, school platform, edtech)
- The step-check engine as a white-label API, no Prepzy branding, one key per tenant, per-exam
  access, rate limits, optional private question banks. [docs/12]
- A fail-closed verdict you can defend to a student: proven wrong, proven right, or "take another
  look". Published benchmark with sample sizes and 95% bounds. [docs/27]
- You keep your own student records; the API accepts no student data. [docs/12]
- Terms, pricing and any service level are agreed individually (nothing is priced in code for B2B).
- Do not offer an accuracy SLA or a "free if wrong" guarantee until counsel and the engine track agree
  (docs/12 floats one as an idea only).

## 4. Pricing-page copy
Plans are exactly `billing.PLANS` plus `FREE_LIMITS`. India is charged in rupees (Razorpay), other
countries in US dollars (Stripe). [billing.py]

**Headline:** Start free. Pay once for a pass.
**Sub:** Passes are one payment for a set number of days. Nothing renews automatically.

| Card | Price | Lines |
|---|---|---|
| Free | ₹0 / $0 | 15 practice questions a day; 3 working checks a day; 1 timed section a day; no AI tutor |
| 1-month prep pass | ₹699 / $14 for 30 days | Unlimited adaptive practice; full timed sections; twin questions for every mistake; Talk it through mistake tutor; 30 working checks a day; 20 tutor messages a day |
| 3-month prep pass | ₹1,799 / $35 for 90 days | Everything in the 1-month pass; best for a full prep cycle; saves ₹298 / $7 against three 1-month passes |

Footnotes: "Students under 18 need a guardian's approval (by email link) for AI-assisted features."
"Refunds and disputes: see the refund policy (draft)." Taxes: say nothing until counsel decides
whether prices are tax-inclusive. [open item]

Button text: "Start free" and "Choose in the app". Avoid "Buy now" urgency, countdowns or fake discounts.

Pricing FAQ answer (quotable): "Prepzy is free with daily limits. Paid passes are single payments
with no automatic renewal: the 1-month prep pass is ₹699 in India or $14 elsewhere for 30 days, and
the 3-month prep pass is ₹1,799 or $35 for 90 days."

## 5. App Store and Google Play listing drafts
Prepzy is a web app today; there is no native or wrapped app in the repo. These are drafts for a
future wrapper. Store policies on minors (Apple Kids Category, Play Families) and on "educational"
claims need a check before submission [COUNSEL]. Do not publish screenshots that imply real-photo
accuracy.

### Apple App Store
- **Name (30):** Prepzy Global: Exam Prep  (26)
- **Subtitle (30):** Find your first wrong step  (26)
- **Promotional text (170):** Photograph or type your maths working. Prepzy finds the first wrong step, never guesses when unsure, and gives you a fresh question on that mistake.  (about 165)
- **Keywords (100, comma-separated, no spaces):**
  `SAT,ACT,GRE,GMAT,LSAT,IELTS,TOEFL,math,test prep,practice,mock,mistakes,working,step check`  (92)
- **Description:** use the long description below.
- **Category:** Education. **Age rating:** to be decided with counsel (minors, AI features).

### Google Play
- **Title (30):** Prepzy Global: Exam Prep  (26)
- **Short description (80):** Find the first wrong step in your SAT, ACT, GRE or GMAT maths working.  (72)
- **Long description (4000 max; about 2,100 used):**

> Most practice apps mark your final answer and move on. Prepzy shows you which line of your working went wrong.
>
> HOW IT WORKS
> 1. Photograph or type your working. For photos, you check and correct the text we read before anything is judged.
> 2. Prepzy re-derives each line with code and marks the first step it can prove wrong. If it cannot tell, it says "take another look" instead of guessing.
> 3. You get a fresh, different question built around the same mistake, with a named reason it happens.
> 4. A skill counts as mastered only when you get new questions right.
>
> BUILT NOT TO CRY WOLF
> Code, not an AI model, decides every verdict and answer key. In our synthetic benchmark (template-generated questions, typed working) Prepzy gave 0 wrong verdicts and marked 0 correct steps wrong across 32 test slices. Real photographed handwriting has not been benchmarked yet, and Prepzy will decline to judge some real-world working.
>
> WHAT IS COVERED TODAY
> • Working checks, adaptive practice and timed mocks: SAT Math, ACT Math, GRE Quantitative Reasoning, GMAT Quantitative Reasoning.
> • Practice with a named trap for every wrong option, and timed simulations where noted: SAT Reading and Writing, GRE Verbal, GMAT Verbal (23 questions, 45 minutes), GMAT Data Sufficiency, LSAT Logical Reasoning (two sections), plus ACT English and Reading practice.
> • Starter banks: IELTS Reading, TOEFL Reading and Build a Sentence.
> Not available yet: ACT Science and Writing, GRE Analytical Writing, other GMAT Data Insights types, LSAT Reading Comprehension, IELTS and TOEFL Listening, Speaking and Writing.
>
> PRICING
> Free every day: 15 practice questions, 3 working checks, 1 timed section. Paid prep passes are a single payment for 30 or 90 days. Nothing renews automatically. Prices are shown in the app.
>
> YOUR DATA
> Download all your data or erase your account from Settings. Photos are not stored. Students under 18 need a parent or guardian's approval for AI-assisted features.
>
> Prepzy is independent and is not affiliated with or endorsed by the College Board, ACT, ETS, GMAC, LSAC or IELTS. Practice scores are estimates, never official scores.

(In-app prices must be the store's own price tiers; the INR/USD amounts in `billing.PLANS` would
need store-price mapping. If a store requires in-app purchase for digital goods, the Razorpay/Stripe
flow cannot be used inside the app [COUNSEL / BUSINESS].)

## 6. Open items for the business
1. Confirm the production domain (default `https://global.prepzy.ai` is an assumption) and the contact mailbox `contact@prepzy.ai`.
2. Decide whether the marketing home should live at `/` (today `/` is the student app; marketing is `/home`).
3. Provide a real social share image (none exists; Open Graph uses a text-only card).
4. Any testimonial, user count, rating or score-gain claim needs real evidence first.
5. Store listings need native packaging, screenshots and age-rating decisions.
