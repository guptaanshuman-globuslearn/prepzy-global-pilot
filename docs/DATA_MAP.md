# Where student data lives, and for how long (20 Nov 2026)

Source of truth: `src/prepzy_check/retention.py` (every period is a constant there), `migrations/*.sql` (every table), `erasure.py` (account deletion). This sheet is a plain-language summary. Where it says "not verified", the statement comes from reading code and has not been run against a live system.

## 1. One place for everything: the database
Student data is stored in **one PostgreSQL database** (SQLite on a laptop or in tests). There is **no separate file or object store**: even photos are rows in the database. Backups of the database therefore contain everything below, and the backup retention you choose becomes part of the data-retention promise (a deleted row can survive in a backup until that backup expires). Nothing is stored in a third-party analytics or storage service by the app itself.

## 2. What is stored, where, how long
| Data | Where | Kept for |
|---|---|---|
| Account: email, name, birth year, country, password hash, consents, Terms/Privacy acceptance versions | `accounts`, `consent_log`, `legal_acceptance`, `guardian_*` | While the account lives; deleted on erasure |
| Pilot consent records (a guardian's signed pilot consent recorded by the Owner in CMS > Pilot consent, D38: guardian name, hashed email, where the signed form is kept) | `guardian_consents` (written to the audit log) | While the account lives; deleted on erasure |
| Practice answers (which question, response, correct, seconds, the mistake named) | `attempts`, `learning_events`, `mistakes`, `skill_profiles`, `ability` | **While the account lives** (the history that drives the plan, progress and delayed review); deleted on erasure. No automatic inactivity expiry yet: a counsel decision |
| Typed working checked against a bank question | The verdict and result are kept (`check_attempts` 1 day for retries; the named mistake and proven line live on in `learning_events`/`mistakes`). The typed text of a question that is **not** in the bank is kept 30 days (`offbank_evidence`), then set to empty | As stated |
| **Handwriting and photo uploads** (the original photo or PDF, the resized page views, both readers' readings, the student's confirmed lines, versions) | `tx_assets` (original bytes stored **inside the database as base64**), `tx_pages`, `tx_runs`, `tx_candidates`, `tx_versions`, `tx_submissions` | **30 days** (`PREPZY_TRANSCRIPTION_RETENTION_DAYS`), then the whole submission is hard-deleted together; also on student "Discard" and on erasure |
| Ink drawn on the writing pad | Sent as a stroke record with the submission (same `tx_*` tables, same 30 days). While drawing it is only in the browser session (`sessionStorage`), cleared on discard | 30 days if submitted; otherwise gone when the tab closes |
| **Photos added during a timed section** (the photo button on a timed section, mock or timed practice question) | **Only in the student's own browser (IndexedDB, this account) until the section is submitted.** Nothing is uploaded or read during the section. After submission the student chooses "Read it now": the file then goes through the normal transcription pipeline and the `tx_*` rows above (30 days). "Discard", sign-out, "sign out everywhere" and account erasure delete the local copy | Until read, discarded or the browser data is cleared |
| Scratchpad text (every working screen, and the text attached to an Ask Prepzy message) | The student's browser `sessionStorage` only, per account and question. When the student taps "Add my working" in Ask Prepzy, up to 3,000 characters go with that one message (`working_text`) and are stored as part of the chat (30 days). A confirmed photo is attached by its transcription id only | Tab session / 30 days if attached |
| **Private thoughts / scratch in "Thinking Space"** | **Only on the student's own device** (browser storage). Never uploaded, never sent to a model, never in a backup | Until the student clears it or the browser does |
| OCR text of a photo preview | `photo_check_previews` | 20 minutes |
| Ask Prepzy in-app chat | `assistant_messages` | 30 days |
| Marketing-page chat | **Not stored.** Only a keyed-hash rate-limit counter (2 days). An email the visitor chooses to give goes to `site_contacts` | 180 days, deleted on request |
| "Request a demo" form on the home page (name, email, exam, role, optional message up to 500 characters; a keyed hash of the network address for the rate limit, never the address). The owner is emailed a copy through the email provider (`PREPZY_DEMO_REQUEST_EMAIL`) | `demo_requests` (migration 0038) | 180 days; deleted on request by email (CMS > Demo requests) and with an erased account's email |
| Guided "Solve it step by step" working | `guided_sessions` | 30 days after the last step |
| Product analytics and funnel events (pseudonymous, adults only) | `analytics_events`, `funnel_events` | 13 months |
| AI usage per call (student, feature, tokens, cost) | `llm_usage` | 90 days; daily totals kept without a student column |
| Payments | `checkouts`, `payment_events`, `subscriptions` | Kept for tax law; pseudonymised on erasure. Card details never touch us (Razorpay and Stripe) |
| Sign-in sessions, reset links, login failures | `auth_*`, `password_resets` | 1 day after expiry; failure log 1 hour |
| Staff (CMS) accounts, sessions, audit log | `staff_*`, `cms_audit` | Audit log is kept; sessions 1 day after expiry |
| Question reports from students | `item_reports` | Closed: 180 days; open: until resolved |
| "This verdict looks wrong" reports | `check_verdict_reports` (migration 0032) | 90 days; deleted on erasure |
| In-app ratings: 1-5 stars, optional comment (max 500 characters), screen, exam, input mode; skips; the Owner's approve-for-site mark | `feedback_ratings` (migration 0037) | 365 days; deleted on erasure |
| Consent to quote a comment on the website (first name and exam only; off by default; refused for possible minors and unknown ages) | `feedback_publish_consent` (migration 0037) | While the account lives (withdrawing clears every approval); deleted on erasure |
| Reviews-due email: the student's on/off choice and the last day one was sent (B4; mail kind `review_reminder`, sent to the account email through the email provider) | `review_reminders` (migration 0036) | While the account lives; deleted on erasure |
| Daily verdict counts (no working, no text) per student, and per exam section | `check_outcomes` (migration 0031), `check_outcomes_exam` (migration 0034) | 180 days; deleted on erasure |
| Spacing-ladder restart point per fixed mistake, and the student's own memory resets (when, row counts only) | `mistake_spacing`, `memory_resets` (migration 0035) | While the account lives; deleted on erasure |
| Study goal per exam (test date, target score, hours a week) | `exam_goals` (migration 0040); the active goal stays in `goals` | While the account lives; deleted on erasure; in the export |
| Choice to keep handwritten pages 12 months (D45; each yes or no with its time, the text version shown and where; adults only, never pre-ticked) | `handwriting_image_optin` (migration 0039); uploads made while it is on carry `tx_submissions.keep_images = 1` | The choice: while the account lives, deleted on erasure. Marked uploads (photos, PDF pages, ink renders, raw strokes, readings, confirmed lines): **12 months** from upload instead of 30 days; withdrawal clears the marks and the next retention run deletes those past 30 days. Exported by the Owner only (CMS > Handwriting images, audited) as a ZIP with a pseudonymous manifest, no name or email |

## 3. Who else receives student data (only when that feature is used)
- **OpenAI** (model `gpt-6-luna`): the pages/photos for handwriting reading, the in-app assistant's prompt, optional chat rephrasing. Only for students the consent rule allows (adults, or minors with a guardian's emailed approval; under 13 never).
- **Mathpix**: the page image, for the second independent handwriting reader.
- **Email/WhatsApp providers** (SES or SMTP; AiSensy for WhatsApp codes when enabled): the address or number and the message (account mail, the opted-in weekly `digest`, and the daily `review_reminder` "reviews due" email, which holds only a count and links).
- **Razorpay / Stripe**: payment details, handled by them.
Vendor data terms and training/retention settings must be confirmed by counsel before a public launch (not done). For the pilot, the owner's one-line risk acceptance replaces counsel sign-off (D40).

## 4. Student rights in the product
Export (`/v1/me/export`) and erasure (`/v1/me/erase`) cover the tables above, including all seven `tx_*` tables (`tests/test_erasure.py`). The retention job (`scripts/daily_jobs.py`, and a background loop in the app) hard-deletes expired rows.

## 5. Things the developers must know / decide
1. **Photos live in the database.** For a pilot (tens of students, 30 days; 12 months for adults who opt in, D45) this is fine and keeps backup and erasure simple, but large photo volumes will bloat the database. Before real scale, move `tx_assets.data_b64` to object storage (for example DigitalOcean Spaces) with the same 30-day delete. Not built.
2. **Backups outlive deletes.** Set database backup retention (for example 7 to 14 days) and state it in the privacy notice.
3. **History length:** learning history is kept for the life of the account; transcription originals 30 days; chat 30 days; analytics 13 months. Counsel should confirm these and whether an inactivity expiry is needed.
4. **Logs:** application logs are JSON and must not contain answers, photos or tokens (the retention and observability tests check the main paths; not verified end to end on a real host).
