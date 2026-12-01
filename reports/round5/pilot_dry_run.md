# Pilot dry run (18 Nov 2026)

Dry run of the `docs/68_STUDENT_TEST_KIT.md` flow on fixture data, as `docs/70_NEXT_BUILD_BRIEF.md` ("Pilot launch") asks
before any real session. Script: `PYTHONPATH=src python scripts/pilot_dry_run.py` (about 60 seconds, no model, no network,
in-memory database, synthetic `example.test` students; it prints JSON and writes nothing). It also reran
`scripts/abstention_report.py` on the committed fixture (`tests/fixtures/abstention_sessions.json`, `--min-cell 1`): the table
printed as documented (GRE in bank 66.7% right / 33.3% wrong / 0% abstain, GRE off bank 33.3% / 0% / 66.7%, SAT in bank suppressed
at the default minimum of 5 students).

This is an engineering rehearsal of the product's routes and reports. It is not a student session, produces no evidence about
students, and does not replace the moderated sessions or the thresholds in `docs/69`.

## What was driven

Real routes, scripted students: 15 adults (5 each on SAT Math, GRE Quant and GMAT Quant, all agreeing to research use at
sign-up), plus two controls (an adult who did not agree to research use, and a 2010-born student with a guardian email).
Per student: sign-up, the demo hand-off (`POST /v1/onboarding/demo-attempt`), the 12-question diagnostic (answered to the end),
the diagnostic report, a typed check of wrong working on a bank question, a typed check of right working on a question typed in
from outside the bank, the first mistake's fresh question (for 9 of 15), a second fresh question (for 6), and the upgrade decision screen.
Then the ten funnel events, the admin funnel report and the abstention report were read the way the owner would.

Done directly in the database because the routes cannot be driven in a rehearsal (labelled in the script as "direct"): moving two
accounts' creation date back nine days with one practice event on day 8 (for `day7_return`), and one payment through the billing
hook (for `paid`).

## The ten funnel events

Distinct students per event, from the funnel tables.

| Event | Students | How it came about | Result |
|---|---|---|---|
| `demo_start` | 15 | demo hand-off route | works |
| `demo_complete` | 15 | demo hand-off route | works |
| `signup` | 16 | sign-up route | works: 15 adults plus the adult who did not agree to research use (by design: the funnel counts adults who accepted the terms; the abstention report reads only research consenters). The minor has none |
| `baseline_done` | **0** | none | **GAP 1** |
| `first_check` | 15 | derived from the learning ledger | works |
| `first_repair_success` | 9 | derived from the ledger after a correct fresh question | works (9 of 9 attempts) |
| `transfer_success` | 0 | not reachable in a session | by design, see note |
| `day7_return` | 2 | derived from the ledger | works (date moved directly) |
| `upgrade_view` | 15 | decision screen | works |
| `paid` | 1 | billing hook (direct) | works (no gateway used) |

Controls: the possible minor has no funnel events; the adult who did not agree to research use has only `signup` and is absent
from the abstention report (15 consented students read, not 16).

Note on `transfer_success`: after a correct fresh question the next step for the mistake is `wait` (spacing), so no transfer is
offered within one 45-minute session. That matches the kit ("often not reached in one session: record not reached") and means the
pilot cannot measure transfer; delayed retention needs a return visit, as the brief says.

## Gaps found

1. **`baseline_done` is never recorded (P1).** The event is allow-listed (`funnel_events.py`) and `docs/66` section 1 says the
   journey code writes it when the one baseline finishes, but no code path calls it: all 15 diagnostics finished, the journey
   reports `baseline_done` true for all 15, and the funnel has none. Effects: the funnel's step from sign-up to baseline is
   empty, so "time to first insight" cannot be read from events (the observation sheet's clock remains the only source), and the
   kit's rule "compare the sheet with the events" fails for this step. Fix, outside this helper's scope (application code): record
   `baseline_done` where the diagnostic finishes (the session-finished or diagnostic-report path), with a test; update `docs/66` if
   the wording changes.
2. **The abstention report counts lines, not checks, and can read 0% abstention while every check was a dead end.** In the dry run
   all 15 off-bank checks on the live path ended `needs_review` ("We could not check this one automatically"), yet the report shows
   0.0% abstained for SAT and GRE off bank, because in this fixture the individual lines that were checked were proved true (the
   verdict was held for lack of a key). The owner would read 0% when the student saw a dead end 5 times in 5. Suggested change
   (report code, not the checker): add a check-level count of verdicts (`correct`, `incorrect`, `needs_review`) next to the line
   shares. Until then, read dead ends from the observation sheet's abstain-moment field and the check verdicts.
3. **The first off-bank typed check per exam section after a server start is slow (P2).** Medians were about 0.05 seconds, but
   the first off-bank check of each section took 29.2 s (SAT), 18.8 s (GRE) and 9.8 s (GMAT) here (a sandbox, so absolute times
   will differ). That would be the first student's first check of an off-bank question. Warm the lookup at start-up, or tell the
   moderator to run one throwaway off-bank check on each section before a session. Not investigated further.
4. **Small-cell suppression leaves no margin.** Both the admin funnel and the abstention report hide cells under 5 students.
   With the planned 5 students per exam, one dropout hides that exam's row; the admin funnel already hid `baseline_done`,
   `transfer_success`, `day7_return` and `paid` (fewer than 5). In a 12 to 15 session pilot the sheet is the primary record,
   and counts such as "3 of 5" must come from it. Recommend recruiting 6 or more per exam if the aggregate reports are to be
   read, or accept that they will be partly suppressed.
5. **The abstention report only sees about the last day of checks** (documented in `docs/68` section 6, and in the report's
   own note): the per-line results are deleted by retention after one day. The dry run did not run the retention job. The owner
   must run the report every session day and keep the printed aggregates. A de-identified daily snapshot (a new table and
   migration) remains undecided.
6. **Every bank-question check here used the same synthetic wrong working**, so the proved-wrong and abstention shares in the
   table are not information about the checker. Only the plumbing was tested.

## Passed

- Sign-up with terms and research consent, the demo hand-off, the diagnostic, typed bank and off-bank checks, the mistake loop,
  the decision screen and the funnel and abstention reports all ran without an HTTP error (0 failed steps).
- Consent rules held: no funnel event for the possible minor, no abstention data for the adult without research consent.
- Events and the ledger agree where both exist: 9 correct fresh answers gave 9 `first_repair_success`.
- The reports expose no ids or line text (aggregates only; suppression applied).

## Not covered by this dry run

The browser app and its screens at 360 and 390, the real demo pack (the hand-off used a placeholder sample id for all three
exams), the guardian approval flow for a possible minor, real consent screens, payment gateways, photo or handwriting (off),
the tutor trial (off), screen recording, and whether the live checker has a model configured in the pilot (this run had none, so
off-bank typed checks all returned `needs_review`; with a model on the v1 path the result will differ). Real sessions with the
sheet remain the test of whether a student reaches a dead end.

## Before the first real session

Fix or accept gaps 1 and 3; decide whether gap 2 needs the check-level count; fill in and sign `docs/69_OWNER_THRESHOLDS.md`;
prepare guardian approvals for any under-18 student; recruit at least 6 students per exam if aggregates are to be read.
