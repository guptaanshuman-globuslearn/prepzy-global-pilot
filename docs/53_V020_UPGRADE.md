# 53. v0.20 upgrade: exam-aware app, configurable limits, Question studio

Status: current. Development build on top of 0.19.2-rc1 (the release record is not regenerated).

## 1. Student app

| Change | Where |
|---|---|
| Grouped navigation: Study, `<exam>` skills, Review, Account, Other exams | `web/app.html`: `NAV_GROUPS`, `FEATURE_FAMS`, `navGroups()` |
| Goal card in the rail (exam, target, days to go) | `railGoal()` |
| "Your `<exam>` toolkit" on Today, ordered by the goal | `EXAM_FOCUS`, `examFocus()` |
| Section picker lists the student's exam first | `examPicker()` |
| Exam player: answered count, progress bar, 5-minute warning, centred column, bare-key answers | `examDone()`, `examProgress()`, `examKeys()`, `setTm()` |

Which tool belongs to which exam (`FEATURE_FAMS`): Check my working for SAT, ACT, GRE, GMAT; Writing for
ACT, GRE, LSAT, IELTS, TOEFL; Speaking for IELTS and TOEFL. A tool that does not apply is not removed: it
moves to "Other exams", so links, the tour and a later change of exam keep working.

Order of the toolkit: open mistakes first; within 21 days of the test date the full practice test leads;
otherwise the skills lead. To change a card, edit `EXAM_FOCUS` and the matching `EXAM_PICK` in
`scripts/build_site.py` (the marketing strip says the same thing), then run `python scripts/build_site.py`.

Keys in an exam: `A` to `H` or `1` to `8` choose an option; `Alt+Right`, `Alt+Left`, `Alt+F`, `Alt+G` as before.

## 2. Usage limits (`src/prepzy_check/limits.py`)

The first layer that has a value wins:

1. CMS override: `/cms` → Usage limits (admin). Stored in `cms_meta.usage_limits`, audited as
   `limits.update`, read by every process within 5 seconds.
2. Profile, `PREPZY_LIMITS_PROFILE`: `standard`, `local` or `auto` (default). `auto` gives the local profile
   to a request whose socket peer is this machine while `PREPZY_ENV` is not `production`.
3. Defaults: `billing.FREE_LIMITS`, `billing.PAID_LIMITS` and the generation route values. The terms and the
   pricing page quote these and are unchanged.

| Limit | Published (free / pass) | Local profile |
|---|---|---|
| Practice questions a day | 15 / 10,000 | Unlimited |
| Working checks a day | 3 / 30 | Unlimited |
| Timed sections and mocks a day | 1 / 50 | Unlimited |
| AI tutor messages a day | 0 / 20 | Unlimited (the tutor still needs a pass, consent and a model) |
| Questions per generation run | route value, default 10 | raised to 50 |
| Generated questions per route per day | route value, default 50 | raised to 5,000 |

Routes: `GET /v1/cms/ai/limits` (`ai.view`), `PUT /v1/cms/ai/limits` (`ai.configure`) with
`{"free": {"practice": 40}, "paid": {...}, "generation": {"daily_item_cap": 2000}}`; a value is a whole
number, `"unlimited"` or `null` (remove the override). Behind Docker or a proxy the peer is not loopback, so
set `PREPZY_LIMITS_PROFILE=local` or use the CMS page. The AI spend caps (`PREPZY_AI_DAILY_CAP_USD`,
`PREPZY_AI_MONTHLY_CAP_USD`) are separate and unchanged.

## 3. Question studio (`/cms` → Question studio)

Needs the permission `ai.generate` (approver, admin) and `content.draft` for the exam.

1. Put `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in the server environment and restart. Keys are never entered
   in the CMS.
2. AI settings → Generation routes: choose a provider and a dated model for the exam.
3. Question studio: choose the exam section, set a target per skill, press "Plan to reach the target" (or
   type numbers), then "Generate drafts". Runs are split by the per-run cap and stop on a refusal.
4. Each accepted question is a draft revision authored by the requester with AI provenance. It reaches
   students only after validation, a review and approval by a different person (rule 6 is unchanged).

`GET /v1/cms/ai/coverage?cartridge=<id>` returns live questions and open drafts per skill, and whether
generation is ready for that exam.

## 4. Verified

Default suite on SQLite: 1,582 passed, 14 skipped (10 Nov 2026), including `tests/test_v20_limits.py`.
Checked by hand in a browser: sign-up, Today for GMAT, SAT and IELTS, a mock exam on desktop and at 390 px,
CMS Question studio and Usage limits. Not run: PostgreSQL, the browser (e2e) suite, the benchmark gate, and
a live generation call (no API key in the build environment).
