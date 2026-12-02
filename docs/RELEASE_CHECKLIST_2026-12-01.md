# Prepzy Global: 1. Release and Pilot Handoff Checklist

> Added to the repository on 1 Dec 2026. Status of each B item: `docs/PILOT_PROGRESS.md` ("Release checklist B items"). Corrected here: D6 (no site password, owner decision D41). The environment list (C2) is `docs/ENVIRONMENT_VARIABLES.md`; the rollback plan (C3) is `docs/ROLLBACK_PLAN.md`; the developer's main document is `docs/PILOT_PACK_2026-12-01.md`.
### Build `20bc354` · 1 December 2026 · scope: SAT Math, GRE Quant, GMAT Quant (Problem Solving only)

**Purpose.** Only what must be done before the code goes to the developers for hosting and before the first student signs up. Nothing here is a new feature. Everything else is in the companion file, `Prepzy_2_Product_Development_Backlog_2026-12-01.md`, and **none of it blocks deployment**.

**The pilot must prove three things:**
1. Prepzy identifies mistakes safely (no false "wrong" verdicts; says "I can't prove it" when it can't).
2. Students correct them (fix the line, then pass a fresh twin question).
3. The improvement lasts (delayed review).

**Ground rules:** code decides correctness; no screen claims a feature that is off; after the freeze only owner-approved changes (D43); author is never the approver for content.

**Status labels:** **Verified** = I saw it in the code or the running app. **Reported** = the developers' own docs say so. **Check** = I could not confirm; someone must.

---

## A. Owner decisions (no code, do today)

| # | Decision | Notes |
|---|---|---|
| A1 | Written, dated **one-line risk acceptance**: open sign-up with unrotated keys is accepted for the in-house pilot (D41, D42) | Replaces counsel sign-off for in-house use |
| A2 | Confirm handwriting decisions 3 and 4 (D40) with Aitemir | Currently "assumed, confirm": on a reader disagreement the student sees only Mathpix's reading, never preselected |
| A3 | Name who reads the daily dashboard and who triages false-wrong reports (within 24 hours) | |
| A4 | Tester list and ages. Adults preferred; any 13–17 tester needs the recorded guardian consent (D38) | |
| A5 | **Stop rule:** a confirmed false-wrong verdict pauses new sign-ups until the cause is understood | Suggestion; owner decides |
| A6 | Success bars (section F) written down before day one | |

---

## B. Small code changes before handoff (about one day; no new features)

| # | Change | Why | Status |
|---|---|---|---|
| B1 | After a wrong answer, make one primary button: **"Show me where I went wrong"** (Check my working). Do not hide it under "More for this question" | The product's main idea is hidden from first-time users | Verified in code |
| B2 | Fix the exam picker wording to what is open: **SAT Math**, **GRE Quant**, **GMAT Quant**. Today SAT says "Math, Reading and Writing" and GMAT shows "Quant, Verbal, Data Insights" | Contradicts the "advertise only what is on" rule | Verified in app and code |
| B3 | Confirm the GMAT hub does not show **Data Insights** or **Verbal** cards to students while they are closed (the static config at `web/app.html` line 1204 lists them; the marketing site marks DI "Coming soon") | A closed section must not be reachable | **Check** |
| B4 | Add a **review-due reminder**: a daily email "You have N reviews due (about M minutes)", or have the pilot lead message each tester | Reminders are in-app only; without one, "revisit later" measures memory, not the product | Verified: no sender found |
| B5 | Today shows **one** top message (baseline or setup), not two | Competing calls to action | Verified in the running app |
| B6 | Check my working: put the **writing area first**; pre-select the question when coming from Practice | Handwriting is the differentiator but sits under a collapsed "Scratchpad" | Verified in the running app |
| B7 | Label the SAT calculator honestly: "Basic calculator. The real test has a graphing calculator (Desmos)" until a graphing tool exists | The mock offers a "Practice calculator" only; no graphing tool found | Verified in code |
| B8 | Confirm the GMAT Quant mock has **no calculator** (the real test has none) and the GRE Quant mock has a **basic** on-screen calculator | Fidelity | Reported: formats in `mocks.py` match; **Check** in the running mock |
| B9 | Confirm no **AQuA-RAT import** row reaches students without human approval and solver agreement. The files hold 166 GMAT and 169 GRE rows tagged "imported"; the developer docs say AQuA rows are "NOT served: crowd-sourced, known wrong keys" | A wrong key would be a false verdict on the student's own correct answer | **Check** |

---

## C. Handoff package (so the developer does not guess)

1. `docs/HOSTING_DIGITALOCEAN.md` and the developer handover (exist).
2. **Environment variable list**: name, purpose, required or optional, example format. Never values.
3. **Rollback plan**: return to the previous tagged build in under 10 minutes; restore the database from backup. Rehearse once.
4. **Known issues at freeze** in one place: lint reports old style findings; some tests fail under heavy parallel load but pass alone; D40 assumptions; nothing run yet on PostgreSQL/Linux or real devices; question work (GRE Quantitative Comparison, five missing SAT skills) is on a separate branch.
5. Tag the exact commit; both sides refer to the tag only.
6. Signed go/no-go (section G).

---

## D. Developer tasks (hosting)

1. Deploy per the hosting guide. Run `python -m prepzy_check.config check` clean.
2. `scripts/regression.sh full` on **Linux with PostgreSQL** (not yet run anywhere). Run the two Node-dependent markdown tests too.
3. **Mail end to end**: sign-up verification arrives, resend works, review-due email (B4) arrives.
4. Two staff accounts with a second factor; one **backup restore** drill; an uptime check on `/healthz`.
5. **Provider spend limits and alerts** at OpenAI and Mathpix (the keys stay unrotated, so these are the only protection).
6. **No site password** (owner decision D41): do not add Caddy `basic_auth`; sign-up needs a confirmed email and AI spending is capped.
7. Photo input works on the server (it was greyed out on my local copy because no reader was configured).

---

## E. Real-device test (30 minutes, before testers sign up)

On **iPad with Apple Pencil**, **an Android stylus phone or tablet**, **iPhone camera** and **Android camera**, plus finger input and a laptop trackpad:
1. Sign up, pick an exam.
2. Get a question wrong; tap **Show me where I went wrong**.
3. Write a **5 to 10 line solution** (pen or photo). Scroll the pad with a finger, erase, undo, redo.
4. Submit. Confirm any uncertain symbols. Get a diagnosis.
5. Fix the line, then beat the twin question.
6. Close the tab mid-way and reopen: the strokes and text are still there.
7. Record: seconds to confirm, number of confirmations, anything that fought the interface.

**The question to answer:** can a student write 5 to 10 lines comfortably and get useful feedback without fighting the interface?

---

## F. Pilot operation

### F1. Tester script (suggested)
Sign up and pick an exam → do 5 questions → check working typed, then handwritten → fix the line → beat the twin → return two days later for the review that is due → use Ask Prepzy once.

### F2. Daily readout (staff page; all exist or are in the freeze list)
Checks run; "take another look" share; **false-wrong reports (target zero)**; loop rates (diagnosis agreed, repair done, twin correct, review done); handwriting friction (confirmations and corrections per page, abandoned submissions); AI cost per student against the caps; errors.

### F3. Success bars (suggested starting points; the owner sets the real ones)
| Measure | Bar |
|---|---|
| Confirmed false-wrong verdicts | 0 |
| Abstention on bank questions | under 10% |
| Students with a diagnosis who complete one full loop (wrong → fixed → twin correct) | at least 60% |
| Twin success after repair | clearly above the student's normal success on that skill |
| Delayed review success | reported; no bar in week 1 |
| Lines needing confirmation per page | falling over the week |
| Second session within 3 days | at least 50% |

With fewer than about 15 to 20 testers, treat all results as early signals, not proof. There is no comparison group.

### F4. Routine
Watch the first three tester sessions live. Triage every "this verdict looks wrong" report within 24 hours; add each confirmed case to the checker's golden set so it can never recur.

---

## G. Go / no-go (owner signs)

- [ ] A1 to A6 done
- [ ] B1 to B9 done or logged under known issues with a reason
- [ ] C1 to C6 in the package
- [ ] D1 to D7 done by the developer
- [ ] E real-device test passed (or each failure logged and accepted)
- [ ] Freeze: commit tagged, no new features
- [ ] Provider spend limits set and tested

---

## H. Not before the pilot
Add exams, generate more questions, rebuild the CMS, restructure navigation again, build app-store versions, polish animations, open Verbal or GMAT Data Insights.
