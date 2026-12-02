# Developer guidelines for the pilot (from 1 Dec 2026)

> The full pilot document is `docs/PILOT_PACK_2026-12-01.md`; this page is the short version of its rules.

One page. Read it before you change anything during the pilot. Where it and an older document disagree,
`docs/PILOT_PACK_2026-12-01.md` wins, then this page and `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`;
`docs/VISION.md` wins over all of them.

## Why the pilot exists

The pilot answers one question: **does the mistake loop work for real students?** A student types (or writes)
their working, Prepzy finds the first line it can prove wrong, names the mistake, gives fresh questions on that
mistake, and calls it fixed only after a delayed review on a new question (`docs/VISION.md`, the five commitments).

We learn this from what students do and say, not from new features:

- Do they finish the loop: first check, repair, then transfer (`docs/68_STUDENT_TEST_KIT.md`, tasks T1 to T9)?
- Do they trust a verdict, including "I can't pin down the line" (abstention)?
- Is any correct line ever called wrong? The target is zero ("Says wrong" reports in CMS > Pilot monitor).
- How often does a fixed mistake come back? Read it in CMS > Pilot metrics, always with its 95% interval.

If a change does not help answer these questions or fix a bug that blocks them, it waits until after the pilot.

## Rules that never bend

1. **Code decides what is correct.** Models draft, read handwriting and explain; they never set an answer key or a
   verdict (`docs/DEVELOPER_RULES_AND_HOSTING.md`, section 1).
2. **Fail closed.** If the checker cannot prove a line is wrong, it says so and circles nothing. Never "fix" an
   abstention by guessing.
3. **No claim without a measurement.** Public copy goes through `marketing_copy.py` (claims guard) or the claims
   registry with its evidence. No percentages, score gains, "guarantee", "official" or "best". Pilot results are
   published only after they are measured, with their ranges.
4. **Advertise only what is switched on.** The site and the upgrade screen read `billing` and the production flag
   defaults. Handwriting, Checker V2 and pen repair are always described as limited (`site_content.ALWAYS_LIMITED`).
5. **Keep the three exams apart.** SAT, GRE and GMAT students are different groups: separate content, plans, copy and
   analytics. Only SAT Math, GRE Quant and GMAT Quant are open (`catalog.LIVE`).
6. **Minors.** Students aged 13 to 17 use AI features only with recorded guardian consent (D38, handover 4a).
7. **Secrets** live only in the server's `.env`. Never put them in git, chat or email.

## How to work during the freeze

- `main` is frozen at tag `pilot-release-2026-12-02`. Only owner-approved changes go into `main`.
  Everything else goes on its own branch and waits for the owner.
- One change, one commit, with a message that says what changed for a student or for staff.
- Run the tests for what you changed, not the whole suite. For example, site copy uses
  `tests/test_marketing_copy.py tests/test_v24_claims.py tests/test_v25_site.py tests/test_r7_conditional_claims.py`
  and `tests/e2e/test_e2e_site_audit.py tests/e2e/test_e2e_demo_home.py -m "e2e or not e2e"`.
  The full gate (`scripts/regression.sh full`) runs on the server before a release.
- Public pages are generated: edit `src/prepzy_check/site_home.py`, `site_content.py`, `marketing_copy.py` or
  `scripts/build_site.py`, then run `PYTHONPATH=src python scripts/build_site.py` and commit the regenerated `web/`
  files. `build_site.py --check` must print `ok`.
- Rebuild site counts only from a committed question bank. Never rebuild from a folder with uncommitted
  `cartridges/` edits.
- Record what you did and what is still open in `docs/PILOT_PROGRESS.md`. Record owner decisions in
  `docs/OWNER_DECISIONS.md`.

## During the pilot: daily checks (first week)

In `/cms`: Pilot monitor ("Says wrong" reports), Pilot metrics (abstention by exam and input mode, handwriting
friction), and the AI spend. Report anything unexpected to the owner the same day. Do not tune thresholds or
prompts on live students without the owner's approval. Note the change and its date so the metrics stay readable.

## Where things are

| Need | Read |
| --- | --- |
| Host it, go-live checklist | `docs/HANDOVER_DEVELOPER_PILOT_2026-11-30.md`, `docs/HOSTING_DIGITALOCEAN.md` |
| Code rules (checking, chat, handwriting, consent) | `docs/DEVELOPER_RULES_AND_HOSTING.md` |
| What is done, what is open | `docs/PILOT_PROGRESS.md` |
| Product purpose and non-goals | `docs/VISION.md` |
| Owner decisions | `docs/OWNER_DECISIONS.md` |
| Student sessions and what to observe | `docs/68_STUDENT_TEST_KIT.md` |
| Where student data lives | `docs/DATA_MAP.md` |
