# 63. Privacy and tracking rules for pre-signup analytics (marketing demo)

Status: rules written 17 Nov 2026, BEFORE any pre-signup analytics exists (owner instruction 3, docs/61 "Additional
instructions"). Owner: Workstream B. Nothing below is legal advice; counsel reviews before launch.

## What the demo is
A static, recorded demo (`demo_pack.json`, built by `src/prepzy_check/demo_pack.py`). Curated bank questions, working
written by us, verdicts produced by the real code-only checker at build time and re-verified by `tests/test_v25_demo_pack.py`.
No live checker, no model, no server call while a visitor plays it. The visitor types nothing that leaves the browser.

## Rules
1. **Default: no analytics before consent.** The preview and the first release of the demo emit nothing. The
   `track()` function is a no-op unless a first-party client (`window.PrepzyEvents`, Workstream A, contract C3) exists
   and has recorded consent.
2. **First-party only.** No third-party scripts, pixels, tag managers, session replay or fingerprinting. No request leaves
   the origin (the site already ships with zero off-origin requests, docs/50).
3. **No identifiers before sign-up.** No cookies. No IP storage in the event table. `anon_id` is a random per-tab value
   held in memory and is not written to `localStorage`, unless the visitor consents to continue (rule 6).
4. **Allow-listed events only**, snake_case, enums only, no free text: `demo_start` and `demo_complete`
   (props: exam, sample_id, outcome). `signup` is emitted by the app, not the site. Anything else needs this document
   updated first.
5. **Aggregates, not people.** Demo events are counted per sample and outcome for funnel conversion. They are not joined
   to an account unless the visitor signs up and accepts the AI-processing consent (rule 7).
6. **Handoff state (contract C2).** `prepzy.demo.v1` is written to `sessionStorage` when the visitor taps "Save this as my
   first attempt". It is copied to `localStorage` only if the visitor ticks the continue box, can be deleted from the
   demo and from the sign-up screen, and holds six fields: sample_id, exam, ran_at, outcome, first_wrong_line,
   misconception_id. No free text, no student identifier.
7. **Attach only after consent.** The app posts the record once to `POST /v1/onboarding/demo-attempt` after the signed-up
   account accepts the AI-processing consent rules. It is flagged `source=demo`, idempotent per sample and account, never
   counted as independent mastery evidence and never shown as the student's own working.
8. **Minors.** Pre-signup we do not know age. So: no profiling, no personalisation, no retargeting, nothing stored
   server-side. Guardian rules apply at sign-up as for any account.
9. **Do-Not-Track and Global Privacy Control** are honoured: if either is set, `track()` does nothing.
10. **Retention.** Aggregated demo counts follow the analytics retention schedule (`retention.py`); any new table is added
    to erasure, retention, export, a migration and `tests/test_guardian_gates.py` (contract C3).
11. **Honesty on the page.** The demo is labelled "Recorded check". It never says or implies a live check or that an AI
    wrote the verdict. Features behind flags (Checker V2, Transcription V2, handwriting repair, photo checks, full mocks)
    are never shown as generally available.

## App side of the hand-off (18 Nov 2026, Round 5 completion)
The app reads `prepzy.demo.v1` from the `#demo=` fragment of the site's "Create your free account" link (and from
`sessionStorage` or, if the visitor ticked the box, `localStorage`). It validates the six fields, strips the fragment from the
address bar, sends nothing before sign-up, and posts the record once after sign-up. The server answers 403 until the consent
rules are met, so the record waits in the browser; it is deleted after a successful hand-over, a refused record or "Forget it".
`demo_start` and `demo_complete` are written by the server at hand-over for a counted adult, never as anonymous events (rule 4).
