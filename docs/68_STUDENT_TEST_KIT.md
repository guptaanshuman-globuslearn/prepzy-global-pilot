# 68. Student test kit: moderated sessions, observation sheet, metrics and the abstention report

Round 5, Part 3 (`docs/67_ROUND5_COMPLETION_BRIEF.md`). This is the kit only. No session has been run, and nothing here
claims a result. Sections marked **Student-facing** are written to be read aloud or handed over: plain words, no product
internals. Everything else is for the moderator and the owner.

Related: the ten funnel events and their privacy rules are in `docs/66_FUNNEL_AND_CONVERSION.md`; the demo's rules are in
`docs/63_DEMO_PRIVACY.md`; the owner fills in `docs/69_OWNER_THRESHOLDS.md` before the first session.

## 1. Before you start

| Item | Rule |
|---|---|
| Who | Students preparing for SAT Math, GRE Quant or GMAT Quant. Which exam goes first is an owner decision (brief, "Owner decisions" 3); this guide works for all three. Plan about 5 students per exam you test. |
| Where the product is | Open sections only. GMAT Data Insights is "coming soon" and is not tested. For the pilot, handwriting (photo and writing pad) and the tutor try are on (`scripts/pilot_enable.py`) and may be tested. Full mocks are not shown, demonstrated or promised; if a student asks, say "that is not available yet". |
| Length | 45 minutes: 5 welcome and consent, 30 tasks, 10 questions. |
| Roles | One moderator who talks. One note-taker (may be the same person for a first pilot, then the timings are less exact). |
| Device | The student's own phone or laptop, the way they would really study. Note which. |
| Account | The student signs up themselves with their own email. The moderator never types for them, never sets a password, never sees one. |
| Recording | Screen and voice recording only if the student agrees in section 2, and never for a student under 18 unless the guardian also agreed in writing. Without a recording, rely on the note-taker's sheet. Delete recordings after the notes are written up, within 30 days. |
| Pay | Any thank-you voucher is the same whatever the student says or does. Never tie it to buying. |
| Keys and logins | Never write passwords, tokens or keys in notes. |

### Under 18: the guardian rule

A student who is, or might be, under 18 (the app's rule is conservative: if only the birth year is known, assume the
younger age) may take part only when their parent or guardian has approved **before** the session.

1. The guardian reads the form in section 2b and replies in writing (email is fine) with their name and the words "I approve".
   The moderator files the reply and shows nothing from it to the student's notes.
2. The student signs up with their real birth year. The app asks for the guardian's email and sends its own approval
   request. The student does not get the practice features that need approval until the guardian approves in the app. If
   that has not happened, the Owner can record the guardian's signed pilot consent in the CMS (`/cms` > Pilot consent,
   D38), which clears the same features. Otherwise run only the tasks that work without it, or reschedule. Never work around the app's age gate,
   never use a fake birth year.
3. Under 13: do not run a session. The app does not offer these features to under-13 accounts.
4. A guardian may sit in. They may not answer for the student.
5. The student may stop at any time, with no reason and no effect on the thank-you.
6. For a minor, notes are by first name or a code only, no recording unless the guardian agreed, and none of their data
   goes into the abstention report or the product statistics: the app counts adults who have agreed, and nobody else.

## 2. Consent

### 2a. Student-facing: say this at the start

> Thanks for helping. We are testing the product, not you. Nothing you do is a wrong answer here. If something is
> confusing, that is our problem, and it is useful to us.
>
> I will watch what you do and take notes. I may ask you to think out loud. You can stop at any time, skip any question,
> and ask me to delete your notes afterwards.
>
> The notes have your first name or a code, not your email. If you agree, I will record the screen and your voice only so
> I can write the notes up properly; I delete the recording within 30 days. Nothing you say is shared with your school,
> your parents or anyone else.
>
> You will use the real product with your own account, so what you do there is saved to that account like any student's.
> You can download or delete it from Settings whenever you like. Do you agree to take part? Do you agree to the recording?
> (Two separate questions. Either answer is fine.)

Write the two answers on the sheet before going on. If the student says no to taking part, thank them and stop.

### 2b. Student-facing: guardian note (send before the session, for any student who is or might be under 18)

> Your child has been asked to try Prepzy, a study app for maths for the SAT, GRE or GMAT, for about 45 minutes, and to talk
> to us about it. They will create an account, answer some practice questions, type their working, and tell us what they
> think. The app has some features that use outside AI services; they switch on only when a parent or guardian approves in
> the app, and the app will send you a separate email for that. Right and wrong answers are decided by Prepzy's own code,
> not by an AI service.
>
> We will take notes by first name or code. We will record the screen and voice only if you and your child both agree, and
> delete the recording within 30 days. Your child can stop at any time. You can sit in. You can ask us to delete the
> account and the notes at any time. There is no cost and nothing to buy.
>
> To approve, reply to this email with your full name and the words "I approve my child taking part."

### 2c. Optional, adults only: research use

Do not ask this in the session. It is the in-app choice in Settings. The abstention report (section 6) reads only the
records of adults who chose yes there.

## 3. Session script and tasks

Say the task in the student's own exam words. Do not teach, hint, or explain the product. If they are stuck for about 90
seconds, ask "what are you looking for?" and note it. Help only after 3 minutes, and mark the task "helped".

Think-aloud prompt, once: "Please say out loud what you are looking at and what you expect to happen."

| # | Task (what you say) | What you watch for | Funnel event it should produce |
|---|---|---|---|
| T1 | "Here is the website. Take a minute and tell me what it offers and who it is for." (Do not click yet. Then: "Try the sample on the page.") | Do they say it checks their working line by line? Do they understand the recorded sample is a sample? Do they notice the free and paid wording? | `demo_start`, `demo_complete` (only recorded after sign-up and consent, so rarely seen in session) |
| T2 | "Create an account and get started. Do whatever you would normally do." | Hesitations on the sign-up form, age and consent screens; reading of terms; whether the first questions feel like a test or a start. Moderator is silent. | `signup`, then `baseline_done` |
| T3 | "You are done with the first questions. What do you think it has learned about you? What would you do next?" | Can they say, unprompted, what they struggle with and what the app wants next? | none (explain-back score, section 4) |
| T4 | "Open the next thing you would study." | Do they find the next action on the Today screen without help? Time taken. | none (hesitation log) |
| T5 | "Take a question, type your working the way you would on paper, and check it." Use a question they got wrong, or a bank question we pick if none. | Do they type line by line? What do they do when the app says it cannot tell (abstains)? Do they find the next step offered? | `first_check` |
| T6 | "The app says a line is wrong. In your own words, what does that mean?" | Do they understand why, and trust the verdict? Do they argue with it? | none |
| T7 | "Fix it. Do what the app suggests." | Do they finish the repair and the fresh similar question on their own? Where do they stop? | `first_repair_success`; later `transfer_success` |
| T8 | "Where would you see everything you have got wrong so far?" | Do they find Mistakes and its History tab? | none |
| T9 | "What is free and what do you pay for? Explain it to me as if I were your friend." (Student opens the pricing or upgrade screen.) | Accuracy of their explanation. Do they notice "pay once, no auto-renewal"? Do they find a buy button when payment is unavailable? (There must be none.) | `upgrade_view` |

Do not run T9 before T7. A student must have had the chance to fix a mistake before seeing the decision. Do not push anyone to buy.

If a student finishes early, ask them to try a second exam section or the review that comes due; note what happens.

## 4. Observation sheet (copy one per student)

```
Session code: ______   Date: ______   Moderator/notes: ______/______
Exam: SAT / GRE / GMAT      Age group: under 18 (guardian approved Y/N) / 18+
Device: phone / laptop / tablet     Studying how: ______________________
Consent to take part: Y/N    Consent to recording: Y/N    Guardian note filed (under 18): Y/N/NA

CLOCK (mm:ss from the moment they start T2)
  Signup finished ____   Baseline finished ____   First insight shown ____   First check submitted ____
  First wrong line shown ____   Repair finished ____   Fresh question correct ____
  Time to first insight = first insight shown minus signup finished = ____

TASK TABLE         done alone / helped / not done     time     hesitations (screen, what they said)
  T1 Understand offer
  T2 Sign up and baseline
  T3 What it learned about me
  T4 Find next action
  T5 Type and check
  T6 Understand a wrong line
  T7 Repair
  T8 Find history
  T9 Free versus paid

ABSTAIN MOMENT (when the app could not judge a line)
  Did it happen? Y/N   What did the student do next? ______   Dead end? Y/N

EXPLAIN-BACK (score each 0 none, 1 partly, 2 clearly, from what they said unprompted)
  What I struggle with: __   What to do next: __   Why the line was wrong: __   Free versus paid: __

TRUST (1 to 5 each, then their words)
  I believe the app when it says a line is wrong __   I believe it when it says it cannot tell __
  Quote: "________________________________"

PAYING (never prompt a number first)
  Free or paid after today? ______  Why? ______
  Would you pay once for this? Y/N/Unsure    Roughly how much felt fair? ______  Too cheap point? ______
  Who would decide or pay (self/parent)? ______   What would have to be true to pay? ______

TOP 3 PROBLEMS (screen, what happened, how bad: blocker / slow / annoying): 1__ 2__ 3__
SAID SPONTANEOUSLY (good or bad): ______
```

### Metrics (per session, then across sessions)

| Metric | How to read it | Linked event |
|---|---|---|
| Time to first insight | Clock line above. The target from the brief is a first honest insight within 5 minutes. | `signup` to `baseline_done` to `first_check` |
| First-fix completion | Yes if the student finished the repair and answered the fresh question correctly on their own in the session. | `first_repair_success` |
| Transfer | Student answered a different-looking question on the same idea correctly, alone. Often not reached in one session; record "not reached". | `transfer_success` |
| Where they hesitated | Count of pauses over 10 seconds and the screens they happened on. List screens with two or more students. | none (the events cannot see this) |
| Explain-back | Sum of the four 0 to 2 scores, out of 8. Report the share of students scoring 6 or more. | none |
| Day-7 return | Did they come back and do anything between days 7 and 14 after signup? Read from the product, not asked. | `day7_return` |
| Looked at the upgrade screen | Whether and when. | `upgrade_view` |
| Paid | Actual payment only. Stated willingness is not payment. | `paid` |
| Abstain moments | Count, and how many were dead ends (the target is zero dead ends). | none |

How the events and the sheet fit: the sheet is the ground truth for the session; the product's events are the check on it.
Compare them for each student. If the sheet says "repaired" and no `first_repair_success` was recorded, find out why.
Events are recorded only for adults who have signed up and agreed, so a student under 18 has no events at all: use the
sheet only for them, and keep them out of any cross-session count that depends on events.

Small numbers: with about 5 students per exam, report counts ("3 of 5"), not percentages, and make no conversion claim.
The owner's thresholds (`docs/69_OWNER_THRESHOLDS.md`) are judged on the whole group, after reading the sheets.

## 5. Questions to ask (the last 10 minutes)

Ask in this order. Ask open questions first and listen. Do not defend the product.

Understanding and trust
1. In your own words, what does this do? Who is it for?
2. What did it get right about you? What did it get wrong or miss?
3. When it said a line was wrong, how sure were you that it was right? What would make you more sure?
4. When it said "I cannot tell", how did you feel about that? Would you rather it guessed?
5. Would you let it check homework you cared about? What stops you?
6. What is the first thing you would worry about with a tool like this?

Value and paying (ask these without a number first)
7. What do you use now to study maths for this exam? What does it cost you in money and time?
8. After today, would you use this again? When, and for what?
9. What would you be missing if it went away tomorrow?
10. Pay once for a set of days, no auto-renewal: how does that feel compared with a monthly plan? Would you pay for it? Who decides?
11. What would it have to do for you to pay? What would make you never pay?
12. Then ask for a number: "At what price would this feel too expensive to consider? At what price would you doubt it is any good?" Write the numbers down and stop.

Close: "Anything we did not ask that we should have?" Thank them. Remind them they can have their data deleted.

Stated willingness to pay is a weak signal. Treat it as a reason to look harder, never as a forecast.

## 6. Abstention report

What it answers: when students typed their working, what share of lines did the checker prove wrong, prove right, or decline
to judge (abstain), split by exam and by questions in the bank versus questions typed in from outside. This tells us
whether the checker's caution is a problem on real working. It reports only. It never changes the checker, its settings or
any verdict.

Code: `src/prepzy_check/abstention_report.py`, script `scripts/abstention_report.py`, fixture
`tests/fixtures/abstention_sessions.json` (synthetic), tests `tests/test_v25_abstention_report.py`. No new table and no
migration.

```
PYTHONPATH=src python scripts/abstention_report.py --db .data/students.db            # a table
PYTHONPATH=src python scripts/abstention_report.py --db .data/students.db --json
PYTHONPATH=src python scripts/abstention_report.py --fixture tests/fixtures/abstention_sessions.json --min-cell 1
```

How lines are counted: "ok" is proved right; "wrong" is proved wrong; "unchecked", "look again", "off track" and anything
unfamiliar count as abstained (never as proof); the final-answer line and lines after the first proven error are not judged
and are shown as a separate count. Shares are of judged lines.

Rules it follows:
- It reads only adults who said yes to research use in Settings and were certainly adults when they said it (a guardian's
  approval is not enough, a withdrawn yes ends it, unknown age is out). Students who erased their account are gone.
- Typed checks only, finished checks only.
- Aggregates only. No student id, question id or line text is printed. A cell covering fewer than 5 students is hidden (the
  default, set by `--min-cell`; use a lower number only on the fixture).
- It writes nothing.

Limit to know about: the per-line results sit in the checks table, which the retention job clears after one day, so this
report covers the last day of checks. Daily counts are now kept: verdict counts per student and day (`check_outcomes`,
migration 0031) and per exam (`check_outcomes_exam`, migration 0034), kept 180 days and covered by erasure and export. Read
them in the CMS (Pilot metrics) for a test period.

## 7. After the sessions

1. Write up each sheet within a day, then delete recordings within 30 days.
2. Tally the metrics in section 4 for the whole group. Compare with `docs/69_OWNER_THRESHOLDS.md`.
3. List screens where two or more students hesitated or were blocked, ranked by how many.
4. Run the abstention report for the window. If many abstentions are on off-bank questions, say so; do not change the checker.
5. Write down what we would change and what we would not. Do not claim any conversion figure from fewer than about 30 students.
