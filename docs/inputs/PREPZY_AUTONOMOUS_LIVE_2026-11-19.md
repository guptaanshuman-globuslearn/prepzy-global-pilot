# Prepzy: autonomous go-live instruction (owner, 19 Nov 2026, 13:10 IST)

Read with `docs/inputs/prepzy_next_5h_claude_instruction_2026-11-19.md` (v1), `docs/inputs/PREPZY_NEXT_5H_OVERRIDE_2026-11-19.md`
(override) and `docs/inputs/GO_LIVE_PACK_2026-11-19.md`. **Where they conflict, this file wins**, then the override, then v1.

## 1. Owner directives (record as D32 to D36 in `docs/OWNER_DECISIONS.md`; already recorded in the 19 Nov build)

1. **Admin:** `suneesh.co@globuslearn.com` is the product administrator (CMS owner and alert recipient). Set `PREPZY_ALERT_EMAIL` to this address (it exists today and carries spend alerts only; extending it to pause, rollback and promotion alerts is a build item), give the admin an owner-role CMS account, and never put the address in code. The admin receives alerts; no step waits for the admin's approval.
2. **Coverage floor 95%:** the typed checker coverage (the share of checks it can judge) must be at least **95%, for every open exam and every
   input type, on a held-out corpus** (D13). The floor is measured on questions and working the checker was **not tuned on**; a figure on the
   tuned corpus does not count. The zero-error rule stays: 0 wrong verdicts and 0 false alarms (95% upper bound under 1%). Never loosen a proof
   requirement to reach the floor. If the held-out figure is below 95%, report "NOT MET" with the exact gaps and keep working; do not round up.
3. **Transcription:** every handwritten line is read, shown to the student as typed maths beside their writing, and checked **only after the
   student confirms or edits it**. The target is **zero silent corrections and zero checks on an unconfirmed reading**. No OCR or vision system is
   100% accurate; do not claim it and do not write "100% accurate" anywhere. The guarantee is that a misread cannot become a verdict.
4. **Live without a human in the loop:** Checker V2, Transcription V2 and the tutor trial run live on the staged rollout (0, 5, 25, 100) and are
   promoted, paused and rolled back **by code**, using measured evidence thresholds (section 4). People are alerted, never asked to approve.
5. **Handwriting evaluation uses API models** and rendering; figures are labelled "simulated handwriting". Real-device behaviour is measured from pilot
   telemetry, not claimed in advance.

## 2. Checker coverage to 95%: how (use helpers in parallel; each owns its own files)

a. **Held-out corpus first.** Build a new corpus the checker was never tuned on: at least 1,500 working per exam, new questions, several student styles,
   correct and wrong (error injected at a known step), typed. Freeze it; do not look at its failures while tuning (tune on a separate development split).
b. **Abstention causes.** Report abstentions by cause (could not parse, could not map to the question, no proof available, models disagreed) per exam and skill.
c. **Close the causes with proof, not leniency:** more code proof rules per cause (each with a must-refuse test); a third formalisation tier (strongest
   model, two independent formalisers must agree and the code must reproduce the stored key); better parsing of unusual notation, units and words; use the
   question's own givens. Cache by content hash; keep the cost per judged check within the cap in `docs/71`.
d. **Gate:** held-out coverage at least 95% per exam and input type, 0 wrong verdicts, 0 false alarms, first-line precision reported. Update `docs/59`, the trust
   page and the site figures from the report by code (`site_content`), not by hand.

## 3. Transcription: how

Follow the override section 7 (read, show, confirm, then check; no default on disagreement; staged rollout; automatic pause). Add: a simulated handwriting
set of at least 1,000 lines across at least ten handwriting fonts, with noise, skew, smudges and photographed-paper variants; report line exact-match, the share
flagged for confirmation, and **silent corrections (must be 0)**. A page with an unreadable region goes back to the student, never to the checker.

## 4. Replace every human step with automation (build, test, document)

| Today (a person) | Replace with | Who is alerted |
|---|---|---|
| Weekly silent-correction audit by two staff | A scheduled **blind audit job**: a random sample of at least 200 lines per week is re-read by two independent vision models that never see the machine reading; a deterministic comparison against the student's confirmed text; any disagreement above the threshold pauses the flag automatically | admin email, after the pause |
| Promote 5 to 25 to 100 percent | A **promotion controller** (daily job): promotes one stage only when the runbook's evidence thresholds hold (lines read, audit result, no unresolved errors, spend within the cap), otherwise holds; it never skips a stage | admin email on each change |
| Staging rehearsal of pause, resume, rollback, erasure | A CI job that exercises them against a test deployment on every release | none unless it fails |
| Review of reported questions | Two independent reports auto-quarantine an item; a model judge plus the independent solver decides restore or retire; every action is audited | admin email, weekly digest |
| Incident response | Automatic kill switches already built (pause on any unresolved wrong verdict or false alarm), plus error-rate, latency and spend alarms | admin email |
| Release | CI deploys to a canary, watches health and error rate, and rolls back automatically | admin email |
| Support triage | The assistant answers from the facts registry and routes the rest to a ticket with a category; no reply is promised within a time | admin email, digest |
| Spend | Hard caps per feature and per student in the CMS, enforced by code | admin email at 80% |

Things **no code can replace** (say so in the release notes; do not hide them, and do not block the build on them): counsel's sign-off on the privacy and
legal text; a guardian's own consent for a minor (the existing email flow collects it automatically; the admin address is not a guardian); the owner's
acceptance of any legal risk. Until a minor's guardian approves, that account stays on the typed route with no AI processing.

## 5. Documentation (the owner requires it all to be current)

Update, from code where possible: `README.md`, `CHANGELOG.md`, `NEXT_SESSION_PROMPT.md`, `docs/00_START_HERE.md` (index), `docs/OWNER_DECISIONS.md`,
`docs/59`, `docs/64`, `docs/65`, `docs/65a`, `docs/71`, `docs/VISION.md` and the site and trust page figures. Every number (items, counts, coverage, benchmark,
versions, model ids, flags) is read from code or a report; the docs-consistency test enforces it and runs in the fast stage. Mark historical documents as
historical in the index. Remove statements that contradict decisions D15 (Data Insights coming soon) and the Git remote being configured.

## 6. Release and verification

Apply `prepzy-fixes-2026-11-19.patch` (already applied in this build), run the fast, standard and nightly suites and report the durations, fix the 52 remaining lint
findings, re-draw the level-audit sample, run the secret scan, and rebuild the release zip. Commits: authored by Deva Arun Reddy, no co-author or session lines
(standing repository rule). Use helper agents in parallel with written contracts, and a fresh reviewer who re-runs everything. A skipped, timed-out or unrun
check is reported as NOT RUN. State plainly which directive in section 1 is MET, PARTLY MET or NOT MET, with the evidence.
