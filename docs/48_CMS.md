# 48 · Content management system: reference and API

Status: current for v0.22.1-dev (the automated content review boundary is section 10). The CMS is live in the application: the screen is `/cms` (`web/cms.html`), the
API is `/v1/cms/*`, the schema is migrations 0009 (CMS) and 0010 (AI configuration). This file is the reference
for what exists; the request and response shapes below are the ones the code implements. Tests:
`tests/test_v19_cms_foundation.py`, `test_v19_cms_auth.py`, `test_v19_cms_content.py`,
`test_v19_cms_allocation.py`, `test_v19_cms_page.py`, `test_v19_ai_config.py`, browser tests
`tests/e2e/test_cms_ui.py`, cross-module tests `tests/regression/test_reg_cms_marking.py`.

## 1. What the CMS does

1. Content people and admins can **see, validate, edit and approve** every question, answer, explanation
   (solution steps, traps, faster method) and stimulus for all 13 cartridges (SAT, ACT, GRE, GMAT, LSAT,
   IELTS, TOEFL).
2. **Nothing reaches students without two people**: an author, and a different approver. Code validators
   run on every save and block on errors (code decides keys; people decide wording and judgement).
3. It **connects with allocation** in both senses:
   - *serving*: which items students get (live, pulled, restored, new items going live) — the same
     `item_status` table and `reports.pulled_set` predicate that every student-facing path honours;
   - *work*: which staff member reviews or fixes which items, by batch, sample or student report.
4. It is the **dashboard** for each role (section 6).
5. The admin chooses the **AI provider and model** per feature and runs question generation into drafts
   (section 9).

## 2. Roles and permissions (`cms_roles.py`)

**Round 3 (owner decision D6, 17 Nov 2026): the approved role table.** The stored roles `approver` and `admin`
are the **Content lead** and the **Owner** (kept so existing accounts and audit entries stay valid); `owner` and
`content_lead` may also be assigned by name. New roles: **Marketing editor** (`marketing.edit`), **Support**
(`support.lookup`; reads student reports), **Analyst** (`analytics.read`, `ai.view`; no writes), and two
automation identities, **automation_generate** (drafts, runs generation) and **automation_verify** (reviews and
verifies), so that generation and verification are always two different identities. New permissions:
`limits.manage` (Owner, Content lead: usage limits), `flags.manage` (Owner: feature flags and kill switches).
Usage limits now include **Ask Prepzy messages** (kind `assistant`, default 15 free / 150 paid; was a constant).
Feature flags (`flags.py`, `GET/PUT /v1/cms/flags`): on/off, exams, plans and a cohort percentage; the
transcription V2 flag moves only through the approved stages 0, 5, 25, 100 (one step at a time) and pauses itself
when the 95% upper bound of the line-correction rate exceeds its threshold (default 0.15, at least 200 lines).
Every change is audited. TOTP two-factor sign-in was already required for every staff account. See section 11 for the
Round 4 control plane.

| Permission | writer | reviewer | approver | admin |
|---|---|---|---|---|
| content.view | ✓ | ✓ | ✓ | ✓ |
| content.draft (create/edit own draft, submit) | ✓ |  | ✓ | ✓ |
| content.review (comment, request changes, pass) |  | ✓ | ✓ | ✓ |
| content.verify (human-review verdict on a live item) |  | ✓ | ✓ | ✓ |
| content.approve (approve and publish, reject) |  |  | ✓ | ✓ |
| serving.pull / serving.restore |  |  | ✓ | ✓ |
| reports.view |  | ✓ | ✓ | ✓ |
| reports.resolve |  |  | ✓ | ✓ |
| work.view_own | ✓ | ✓ | ✓ | ✓ |
| work.manage (batches, assign) |  |  | ✓ | ✓ |
| audit.view |  |  | ✓ (own exams) | ✓ |
| dashboard.team |  |  | ✓ | ✓ |
| staff.manage |  |  |  | ✓ |
| ai.view (models, routes, jobs, cost) |  |  | ✓ | ✓ |
| ai.generate (question generation into drafts) |  |  | ✓ | ✓ |
| ai.configure (provider and model per feature, generation routes) |  |  |  | ✓ |

* Exam scope: non-admins carry a list of cartridge ids or `*`. Every route that names a cartridge checks it;
  lists are filtered to the scope. Out-of-scope items answer 404 (not 403) so scope does not leak ids.
* **Two-person rule** (`two_person_ok`): the reviewer and the approver of a revision must each differ from
  its author. Admins cannot bypass it. An approver may also be the reviewer.
* Every route calls `ctx.auth.require(request, permission, cartridge)` first: 401 without a staff
  session, 403 without the permission.

## 3. Staff accounts and sign-in (`cms_auth.py`, `cms_auth_routes.py`)

Separate `staff_users` table; student sessions never work on `/v1/cms/*` (guardian-gate test).
* Password: scrypt (same hash as students), 12+ characters, must change on first sign-in.
* **TOTP (RFC 6238, 30 s, 6 digits, ±1 step, no reuse of a step) is mandatory.** Flow:
  1. `POST /v1/cms/auth/sign-in {email,password}` → `{stage:"enroll", otpauth_uri, secret}` (first time) or
     `{stage:"totp"}`; sets a short-lived (10 min) partial-stage cookie.
  2. `POST /v1/cms/auth/totp {code}` → `{stage:"full", staff, must_change_password}`; sets the full session.
     During enrolment the same route confirms the secret and enables TOTP.
  3. `POST /v1/cms/auth/password {current,new}` → `{ok, must_change_password:false}` (12+ characters, not the
     current one, not containing the email name; revokes the person's other sessions);
     `POST /v1/cms/auth/sign-out` → `{ok}` (any stage); `GET /v1/cms/me` → `{staff, must_change_password}`.
  * A partial session answers 401 everywhere except `/auth/totp` and sign-out. While `must_change_password` is
    set, `StaffAuth.current`/`require` answer 403 `"change your password first"` on every route except `/me`,
    `/auth/password` and sign-out. Wrong password or code → 401; an expired partial session → 401 (sign in again).
  * TOTP secret at rest: stdlib encrypt-then-MAC (HMAC-SHA256 keystream + HMAC-SHA256 tag, HKDF keys from
    `PREPZY_AUTH_SECRET`, staff id as associated data); rotating that secret means `cms_admin reset-totp`.
    Authenticator apps show issuer `PREPZY_CMS_TOTP_ISSUER` (default "Prepzy CMS").
* Session: opaque random token, stored as SHA-256; cookie `prepzy_staff` (HttpOnly, Secure, SameSite=Strict,
  path /) or header `X-Staff-Token` (API clients, tests). 12 h absolute, 60 min idle. Cookie requests that
  change anything need header `X-CMS: 1`. The token is never returned in a JSON body.
* Lockout: 5 failed passwords or codes per (account, IP) pair and 20 per IP across all accounts in 15 minutes → 429 with `Retry-After` (seconds). There is no account-wide counter, so a stranger cannot lock staff out. Failures and locks are audited.
  Unknown emails count too. Keys are stored hashed in `staff_login_failures`.
* Staff admin (`staff.manage`): `GET /v1/cms/staff` → `{staff:[row]}`, `POST /v1/cms/staff {email,name,role,exams}`
  → `{staff:row, temporary_password}` (one-time, 20 characters, must change at first sign-in),
  `PUT /v1/cms/staff/{id} {name?,role?,exams?,active?}` → `{staff:row}`,
  `POST /v1/cms/staff/{id}/reset` → `{staff:row, temporary_password}` (TOTP reset, sessions revoked). Row:
  `{id,email,name,role,exams,active,totp_enabled,must_change_password,created,created_by,last_login}`.
  Nobody changes their own role, exams or active flag, or resets themselves (403); the last active admin cannot
  be demoted or deactivated (409). A role, exams or active change revokes that person's sessions. Bad input 400,
  unknown id 404.
* First admin (bootstrap): `python -m prepzy_check.cms_admin create-admin --email <address> [--name <name>]`
  (prompts for the password, prints nothing secret; `--password-stdin` for automation). Run it once per
  environment against the same database as the app (docs/42 section 2). Also `list` and `reset-totp --email`.
* Audit: every sign-in, failure, staff change and content action writes `cms_audit` (no student ids).

## 4. Content workflow (`cms_content.py`, `cms_content_routes.py`)

**Source of truth.** Cartridge files stay the baseline (reviewed in git). A *published* revision becomes an
overlay row in `content_published` that replaces the file version of that item (or adds a new item) in the
live `app.state.cartridges` dict, which practice, mocks, learning and the checker already share. Overlays are
applied at start-up and whenever `cms_meta.content_version` changes (checked at most every 5 s per process, so
several app processes converge). `python -m prepzy_check.cms_content export --out <file>` writes published
overlays as JSONL for a developer to fold back into the cartridge files.

**Content hash.** SHA-256 of the canonical JSON of the item as served. A revision records `base_hash`; approval
fails with 409 if the live item changed since (the author must rebase).

**Validation (code, on every save, submit and approve).** Errors block submit and approve; warnings need
`warnings_ack` from the reviewer.
1. Schema: `Cartridge.item_to_question` (all answer formats, skill and content area exist, key consistent).
2. `content_audit.audit_question` (traps, key-length cue, no_machine_key, English trap checks).
3. Machine key checks where the item carries them (`key_check`, `givens`), and the cartridge's checker
   verifies the key answer is accepted and every trap answer is rejected.
4. Provenance (`provenance.check_item`): originality, no copied official text.
5. Fixed-form rules: an item that sits in a fixed form keeps its answer format and position.
Result shape: `{ok, errors:[{code,message,field}], warnings:[...]}`.

**States.** `draft → in_review → reviewed → published`; side exits `changes_requested` (back to the author),
`rejected`, `withdrawn` (author), `superseded` (another revision of the item was published first).

| Route | Who | Notes |
|---|---|---|
| `GET /v1/cms/exams` | view | cartridges in scope with counts |
| `GET /v1/cms/items?cartridge&q&skill&content_area&serving&review&source&page&per_page` | view | rows: item_id, skill, content_area, answer_format, difficulty, snippet, serving_state, source (`file`/`cms`), author_kind (`human`/`helper`/`template`), last_verdict, open_reports, open_revision_id |
| `GET /v1/cms/items/{cartridge}/{item_id}` | view | item, content_hash, source, serving_state, validation, revisions, reviews, report summary (counts by reason, no student ids) |
| `GET /v1/cms/items/{cartridge}/{item_id}/preview` | view | what a student sees before and after answering |
| `POST /v1/cms/validate {cartridge,item}` | view | no save |
| `POST /v1/cms/revisions {cartridge,item_id?,item,note}` | draft | new item when item_id is absent (id `cms-<cartridge>-<hex>`) |
| `GET /v1/cms/revisions?state&cartridge&mine` | view | |
| `GET /v1/cms/revisions/{id}` | view | revision, item, base item, field diff, validation, comments |
| `PUT /v1/cms/revisions/{id} {item,note}` | author | only in draft or changes_requested |
| `POST /v1/cms/revisions/{id}/submit` | author | needs zero errors |
| `POST /v1/cms/revisions/{id}/review {decision: pass/request_changes/reject, comment, warnings_ack}` | review, ≠ author | |
| `POST /v1/cms/revisions/{id}/approve {comment}` | approve, ≠ author | re-validates, checks base_hash, publishes |
| `POST /v1/cms/revisions/{id}/withdraw` | author | |
| `POST /v1/cms/revisions/{id}/comments {body}` | view | |
| `POST /v1/cms/items/{cartridge}/{item_id}/verify {verdict: pass/needs_fix/fail, checklist, notes}` | verify | checklist: key_correct, one_defensible_answer, explanation_correct, traps_correct, wording_clear, original |
| `GET /v1/cms/items/{cartridge}/{item_id}/history` | view | revisions, reviews and audit for the item |

Hooks for other modules (`ctx.extras`): content calls every function in `ctx.extras["on_published"]`
`(cartridge, item_id, revision_id, staff)` and `ctx.extras["on_verdict"]` `(cartridge, item_id, verdict, staff)`.

## 5. Allocation: serving and work (`cms_allocation.py`, `cms_allocation_routes.py`)

**Serving** (uses `item_status` / `item_audit` from reports.py; actor = staff id):
* `GET /v1/cms/serving?cartridge&state` · `POST /v1/cms/serving/pull {cartridge,item_id,reason}` ·
  `POST /v1/cms/serving/restore {cartridge,item_id,reason}`. Restore needs, after the pull, either a published
  revision of the item or a `pass` verdict on the current hash; otherwise 409.
* New CMS items go live only by approval; a newly published item starts `live`.

**Student reports**: `GET /v1/cms/reports?cartridge&status` (reason, note text, counts; never a student id),
`POST /v1/cms/reports/resolve {cartridge,item_id,decision,detail}` wraps `ItemReports.resolve`.

**Work**: batches and assignments (`review_batches`, `review_assignments`).
* `POST /v1/cms/batches {name, kind: review/fix/write, cartridge, filter:{skill?, content_area?, author_kind?,
  only_unreviewed?, sample_pct?, seed?, max_items?, item_ids?}, due?, assignees:[staff ids], strategy:
  round_robin/unassigned}`; `GET /v1/cms/batches`, `GET /v1/cms/batches/{id}` (progress).
* `GET /v1/cms/work?mine&status&cartridge`, `POST /v1/cms/work/{id}/claim|release|skip`,
  `POST /v1/cms/work/{id}/reassign {assignee}` (work.manage). Assignees must hold the right permission and
  scope for the kind (review → content.verify, fix/write → content.draft).
* Automatic tasks: an item pulled (by reports or by staff) or a `needs_fix`/`fail` verdict opens a `fix`
  task (source `report`/`review`); a published revision closes open fix tasks for that item; a verdict
  closes the reviewer's open review task for that item.
* The 20% human-review sample of helper-written items (docs/46 section 4) is a `review` batch with
  `author_kind=helper, sample_pct=20`, seeded and reproducible; docs/46's named items first.

## 6. Dashboards (`GET /v1/cms/dashboard`, shaped by role)

* writer: my drafts, changes requested, my open tasks (due first), recently published.
* reviewer: revisions in review in my scope (not mine), my tasks, verdicts this week, open reports.
* approver: awaiting approval, pulled items, open reports by item, per-exam coverage, overdue tasks,
  team throughput.
* admin: everything above across all exams, staff counts by role, recent audit.
* Coverage per cartridge: items total / by source and author_kind, human-verified on the current hash
  (count and share), failing validation, pulled, open reports, open revisions.
* `GET /v1/cms/team` (dashboard.team): per staff member in scope, revisions authored, reviewed, approved,
  verdicts, tasks done and overdue, last 7 and 30 days. `GET /v1/cms/audit?cartridge&staff&page` (audit.view).

## 7. UI (`web/cms.html`, served at `/cms`)

Standalone page, same standards as `/admin`: no-index, no-store, strict CSP, no third-party code, 360–1280 px,
keyboard and screen reader, light and dark, reduced motion. Sign-in with TOTP enrolment (QR is drawn locally
from the otpauth URI or the secret is shown for manual entry). Navigation by permission: Dashboard, Items,
Review queue, My work, Batches, Serving, Reports, Team, Staff, Audit, AI settings. Item editor: structured fields per answer
format plus raw JSON, live validation, side-by-side diff against live, student preview.

Browser tests (`tests/e2e/test_cms_ui.py`) drive sign-in with enrolment, the writer, reviewer and approver
journey, verdicts, batches, staff creation, reports with pull and restore, every section at 360 and 1280 px, and
the AI settings screen both against mocked responses and against the real backend. Not driven in a browser:
the 429 lockout, rebase (409) and reassign screens; their API behaviour is tested.

Limits: twins (`twin-*`) cannot be edited, and editing a template-generated item does not change its generator.

## 8. Data protection

No student identifiers in any CMS table or response. Report notes are shown as plain text for triage (as in
the `/admin` screen). CMS staff data exists and is personal data of employees and contractors (`staff_users`:
e-mail, name, role, password hash, encrypted TOTP secret, last sign-in). Staff data: sessions purged a day after expiry, login failures after a day,
`cms_audit` and content history kept for the life of the content [CONFIRM retention with counsel].

## 9. AI configuration (`ai_routing.py`, `cms_ai_routes.py`)

The admin chooses, per feature, which provider and model (or tool) is used. API keys stay in environment
variables and are never stored in the database or shown in the CMS (the CMS shows "key configured: yes/no").
Configuration rows are versioned and audited; the environment (`PREPZY_LLM`, `PREPZY_LLM_MODEL`) is the
fallback when no row exists. Every choice must pass the AI cost rules: dated (pinned) model id, a price, the
capability the feature needs; otherwise the change is refused (422). Budgets, caps, consent and fail-closed
fallbacks are those of `ai_cost.py` (docs/42 section 2, AI cost control) and apply to every configured model.

Features (ids are stable): `assistant_chat`, `ask_question`, `talk_it_through` (tutor), `photo_reading`
(vision), `typed_extraction`, `english_scoring`, `tts`, `stt`, `question_generation`. Kinds: `llm`, `vision`,
`tts`, `stt`, `generation`. Providers: `anthropic`, `openai`, and `browser` (on-device, no server call, the
default for `tts` and `stt`) and `off` (feature uses its code-built fallback only).

| Route | Permission | Body / response |
|---|---|---|
| `GET /v1/cms/ai/catalog` | ai.view | `{providers:[{id,label,key_configured,capabilities}], models:[{provider,model,capabilities,price_in,price_out,pinned}]}` |
| `GET /v1/cms/ai/features` | ai.view | `{features:[{feature,label,kind,provider,model,params,enabled,source:"cms"/"env",updated,updated_by}]}` |
| `PUT /v1/cms/ai/features/{feature}` | ai.configure | `{provider,model,params:{temperature?,max_tokens?,voice?,language?},enabled}` → the feature row |
| `GET /v1/cms/ai/features/{feature}/history` | ai.view | `{history:[{version,provider,model,params,enabled,by,at}]}` |
| `GET /v1/cms/ai/generation-routes` | ai.view | `{routes:[{id,cartridge,content_area,skill,provider,model,enabled,max_items_per_run,daily_item_cap}]}` (`*` = any) |
| `PUT /v1/cms/ai/generation-routes` | ai.configure | `{routes:[...]}` replace-all → same shape; most specific route wins (skill > content_area > cartridge) |
| `POST /v1/cms/ai/generate` | ai.generate + content.draft on the cartridge | `{cartridge,content_area,skill?,count,instructions?}` → `{job_id,created:[revision ids],rejected:[{reason}]}` |
| `GET /v1/cms/ai/jobs` | ai.view | `{jobs:[{id,cartridge,content_area,skill,model,requested,created,rejected,status,by,at,cost_usd,revisions:[draft revision ids]}]}` |

Generated questions never go live directly: each becomes a **draft revision** (new item, provenance
`author_kind: helper`, model id, job id) that must pass validation, a reviewer and a different approver.

**Further fields and rules.** Responses also carry these fields (clients may ignore them):
* Catalog: `price_unit`, `server_speech_enabled` (false). `key_configured` is `null` for `browser`/`off`. Prices are
  USD per million tokens (`null` = no price). `PREPZY_AI_CATALOG` (JSON `{model: {provider, capabilities}}`)
  adds models; built-in entries mirror the price table in `ai_cost.py` plus two OpenAI speech ids (listed only).
* Feature row: also `needs` (capabilities), `key_configured`, `version` (0 for `env`). With `source: "env"`,
  `updated`/`updated_by` are `null`. PUT accepts only `provider, model, params, enabled` (`enabled` defaults to
  true; unknown fields or params → 422). Params: `temperature` 0–2 and `max_tokens` 1–16000 (llm, vision,
  generation; `max_tokens` is a ceiling on each call), `voice` (tts), `language` (tts, stt). 422 bodies carry
  `errors:[{field,message}]`. Unknown feature → 404. Every PUT writes `ai_feature_history` and `cms_audit`
  (`ai.feature.update`).
* Validation (422): provider known; `browser` only for tts/stt; anthropic/openai need their key in the
  environment; model pinned (ai_cost rule), in the catalog for that provider with the needed capability
  (`chat`; `photo_reading` needs `chat`+`vision`), and priced (built-in table or `PREPZY_LLM_PRICES`).
* Generation routes: route fields also `params`, `updated`, `updated_by`. `cartridge: "*"` is allowed only with
  `*` content area and skill (the catch-all). `max_items_per_run` 1–50 (default 10), `daily_item_cap` 1–1000
  (default 50). Duplicates, unknown cartridge/area/skill or a skill outside its content area → 422 with `errors`.
  No route matching → the `question_generation` feature row, else the environment model, with the defaults.
  Audit action `ai.routes.replace`.
* Generate: response also `status` (`done`), `provider`, `model`, `cost_usd`, `estimated`; each rejected entry
  is `{index?, reason, errors?}`. `content_area` may be omitted when `skill` is given. Errors: 404 cartridge
  out of scope, 403 without content.draft, 422 bad input or `count` above `max_items_per_run`, 409 generation
  off for the route, 429 daily item cap (items created today, UTC, per route), 503 when the model call was
  refused (spend cap) or failed (body has `job_id`, `status`, `rejected`; the job row is kept).
* Jobs: newest 100 in scope; also `provider`, `estimated`; `skill` is `null` when none was given.

**Runtime.** Each feature holds an `ai_routing.RoutedProvider` that resolves the feature on every call
(configuration cached, reloaded within 5 s of a change via `cms_meta.ai_config_version`; no restart). With no
CMS row it uses the provider the app started with. A CMS choice builds a provider for
(provider, model, temperature) once and wraps it in `ai_cost.MeteredProvider`, so budgets, caps, the consent
re-check and `llm_usage`/`ai_spend` (recording the model actually called) are unchanged. `off`, a disabled row,
or a missing key raise `AIRefused` and the feature gives its code-built answer (a typed check is still
run by code alone and its result is labelled `ai_paused`; a photo check, which cannot be read without the
model, answers 503 with code `ai_paused` and the unit returned: `tests/test_v19_ai_paused_checks.py`). Feature → cost label: assistant_chat→`assistant`, ask_question,
talk_it_through, photo_reading→`photo_check`, typed_extraction→`check` (step judge and off-bank extraction),
english_scoring→`english_score`, question_generation (no student, so no per-student budget: the call is
reserved against the global daily and monthly caps before it is made, as is every other model call that has
no signed-in student).
**`PREPZY_LLM` stays the master switch:** without it the app starts keyless and stores CMS rows without using
them until it is restarted with a provider. The production start-up check still validates the environment model
and `PREPZY_AI_CATALOG`.

**Speech (tts, stt).** The app speaks and listens on the device (Web Speech API; the IELTS/TOEFL speaking
pages promise audio never reaches Prepzy). Default `browser`. Server speech is **not enabled**: a server provider
for tts/stt is refused with 422 and there is no student speech endpoint. Enabling it would need consent gating for
minors, per-character/per-minute pricing in `ai_cost.py` and app changes; none of that exists.

**Generation pipeline.** Route → limits → prompt (skill/content-area definition, 3–5 live, unpulled items of the
skill as style examples without ids or provenance, originality rules, optional staff instructions) → one
metered JSON call → per item: forced to the requested cartridge/area/skill (other skill → rejected), 5-gram
overlap above 50% with an example or an exact duplicate of a live stem → rejected, then the full validation
pipeline; errors → rejected with codes; otherwise a new draft revision (author: the requesting staff member;
provenance `{source: original_author, author_kind: helper, provider, model, job_id, generated_at}`). Tables
(migration 0010, no student data): `ai_feature_config`, `ai_feature_history`, `ai_generation_routes`,
`ai_generation_jobs`.

## Development sign-in (v0.22.1)

For development and test servers only. With `PREPZY_CMS_DEV_LOGIN=1` (and `PREPZY_ENV` not `production`), the
staff sign-in page shows one button per role: Admin, Approver, Reviewer, Writer. The first click creates
`demo-<role>@prepzy.test` (all exams, an unusable random password) and every click opens a full session without
a password or second factor. Each sign-in is written to the audit log as `auth.dev_sign_in`.

Safety: `python -m prepzy_check.config check` and production start-up refuse the setting; with
`PREPZY_ENV=production` the routes answer 404 even if it is set. Routes: `GET /v1/cms/auth/dev` (on/off and the
role names) and `POST /v1/cms/auth/dev-sign-in` `{role}` (needs the `X-CMS: 1` header). Tests:
`tests/test_v22_cms_dev_login.py`.

To test locally:

```
PREPZY_ENV=development PREPZY_CMS_DEV_LOGIN=1 PREPZY_AUTH_SECRET=$(python -c "import secrets;print(secrets.token_hex(32))") \
  uvicorn prepzy_check.api:app --app-dir src
# open http://localhost:8000/cms and choose a role
```


## 10. Automated content review: a separate publishing path (v0.22.1)

Imported dataset items (CRMQ, AQuA-RAT) reach students through `tools auto-review` (docs/58 section 4), not through
the CMS revision workflow. The two paths stay separate and are labelled so:

| Path | Who approves | Recorded as |
|---|---|---|
| CMS revision | an author, a reviewer and a different approver | `content_revisions`, `content_published`, audit |
| `tools review` (CLI) | a named person, or code when the exact solvers verify | `provenance.approval.kind = "human"` or `"code"` |
| `tools auto-review` | code, from a model translation a confirmation pass reproduces | `provenance.approval` = `{kind: "code", gate: "auto_review", human_verified: false, sme_reviewed: false, run_id, gates_version, code_commit, readers, confirmation_independent}` |

`GET /v1/cms/auto-review` (permission `content.view`, scoped to the staff member's exams) returns, per cartridge:
queued, held with reasons, decisions (approved / rejected / withdrawn), items served from each review path, the last
five runs and the latest wrong-key calibration. The dashboard shows it as "Automated content review". Coverage's
"human-verified" counts only CMS review verdicts; code approval never counts as human verification.

Rollback: `tools auto-review-reaudit --exam X` re-checks every auto-approved item under the current gates and
withdraws failures (out of `imported/`, back to the queue, `withdrawn` in `decisions.jsonl`). A single served item
can also be pulled through the CMS serving controls like any other item. Not yet built: an SME audit sample of
auto-approved items and risk tiers that would require SME approval for weakly checkable question types.

## 11. Control plane (Round 4, Session 4.6; v0.22.1-dev)

What is built and what is not. Nothing here changes what students are taught; it is how staff run the platform.

**Roles (decision D6).** `cms_roles.py` holds the approved table: Owner (`admin`/`owner`), Content lead
(`approver`/`content_lead`), Reviewer, Writer, Marketing editor, Support, Analyst, and two automation identities
(`automation_generate`, `automation_verify`). The staff page offers all of them; unscoped roles (Owner, Marketing
editor, Support, Analyst) are saved with exams `*`. New permissions: `control.view` and `settings.view` (Owner, Content
lead, Analyst: read only), `changes.request` (Owner, Content lead, both automation identities), `changes.decide`
(Owner, Content lead; never automation). `tests/test_v23_cms_control.py` pins the table. Dashboards, the audit scope and
the last-owner guard now treat `owner`/`content_lead` like `admin`/`approver` (before, a role assigned by its new name
saw an empty dashboard).

**Two-person rule, no bypass.** Nobody approves a revision they wrote, whatever their role. The old platform switch
`admin_self_approve` no longer waives this (it is kept in the stored settings for compatibility and ignored; the page
no longer offers it). The admin override still exists but needs a different approver. Retire and restore of items go
through **change requests** (`cms_control.py`, table `cms_change_requests`): an identity with `changes.request` names a
cartridge, up to 200 items and a reason; a different human with `changes.decide` approves or rejects (rejection needs
a reason); automation can request but is refused as a decider; pending requests expire after 7 days; every item is
checked at request time and again at approval, then applied through the same pull/restore code (serving overlay
`item_status = pulled`) that every student route reads. Restore still needs its evidence (a published revision or a
pass verdict after the pull); an item without it is reported as failed and never forced. Routes: `GET/POST
/v1/cms/changes`, `POST /v1/cms/changes/{id}/decide {decision, note}`, `POST /v1/cms/changes/{id}/withdraw`.
Stated exceptions, not hidden: (1) the single immediate `POST /v1/cms/serving/pull` stays one-person because it only
removes an item (fail safe); (2) direct `POST /v1/cms/serving/restore` stays one-person but needs the evidence above;
(3) items approved by `tools auto-review` are approved by code with no human (section 10), which is outside this
workflow. "Retire" here is the serving overlay, not the file overlay `cartridges/<exam>/retired/level.json`, which only
the level audit writes. Other kinds (legal text, pricing publication) can register with `cms_control.register_kind`;
none is built.

**Settings registry (`cms_settings.py`).** Any module registers a typed, bounded `Setting` in code and it appears on
the CMS Settings page and in `GET/PUT /v1/cms/settings` with no edit to `web/cms.html`. Values are validated strictly
(no coercion, finite numbers, min/max, choices); a stored value that stops validating falls back to its default; an
unreadable store returns defaults; each setting names the permission that changes it (default `limits.manage`); every
change is audited with old and new values; read at most every 5 seconds per process. Reading side:
`CmsSettings(store).get("key")` (or `app.state.cms.extras["cms_settings"]`); an unknown key raises. Registered now, for
the marketing chat (the chat itself belongs to Session 4.4 and is not touched here): `marketing_chat.enabled`
(default **off**), `marketing_chat.daily_message_limit` (default 10, 0 to 200), `marketing_chat.daily_spend_cap_usd`
(default 2.00, 0 to 100). The chat must read them on every message and must still go through the consent gate and the
global AI caps; the setting is an extra cap, never a replacement. Nothing in this build reads them yet.

**Control room (`GET /v1/cms/control`, page "Control room").** Read only, counts only (no student ids or messages):
AI spend against the daily and monthly caps with the model and today's spend by feature; feature flags and rollout
stage; students at or above 80% and at 100% of today's limits by feature; content pipeline (revisions by state,
pending changes, items out of circulation, open student reports); sign-ups (7 and 30 days); request latency and server
errors for the routes that record latency; chat switches; recent audit. A section that cannot be read says so instead of
showing zero. A "Not built yet" list on the page names what is missing: error and health probes, Mathpix spend,
activation and learning-loop KPIs with intervals, the lifecycle engine, marketing blocks and the claims registry. The
caps themselves stay environment variables (`PREPZY_AI_DAILY_CAP_USD`, `PREPZY_AI_MONTHLY_CAP_USD`); the CMS shows them.

**Feature flags page.** The flags existed as an API only; there is now a page (Owner changes, Content lead and Analyst
read). Staged flags move one approved stage at a time; re-saving the same percentage no longer restarts the stage clock
the transcription monitor measures from.

**Per-student limit overrides (brief 4.6d).** Table `student_limit_overrides` (student, feature, daily limit, reason,
expiry of at most 90 days). It replaces that one feature's daily limit for that student, up or down, for
`Billing.consume` and `entitlement`; Owner or Content lead; shown under Usage limits. Student keyed: deleted by
erasure, included in the data export, purged one day after expiry by `retention.py`; the audit log records a hash
code for the student, never the id.

**2FA.** Unchanged and now tested for every role: TOTP is mandatory for all staff, a password alone never yields a
usable session. Development sign-in (which skips the second factor) is refused when `PREPZY_ENV=production`.

**Built since (19 Nov 2026):** marketing copy blocks (`marketing_copy.py`, `marketing_copy_cms.py`): five editable strings (hero sentence, footer line, closing call to action heading and sentence, contact email) served on every page through `{{COPY:key}}` tokens, two-person approval, rollback, and a claims guard. To make another string editable add a `Block` to `marketing_copy._BLOCKS` and use `MC.tok("key")` in the builder.

**Not built in 4.6:** the question editor's native learning-design fields, item-quality view and coverage matrix
(4.6b; the existing editor edits the JSON item and the dashboard has a basic coverage table); marketing blocks beyond the first slice (preview,
schedule, the full claims registry) and two-approval legal text and pricing (4.6c); the lifecycle engine, message
matrix, daily email job and re-entry flow (4.6e); the Support student lookup (permission exists, no screen); bulk
retire through the retired file overlay.
