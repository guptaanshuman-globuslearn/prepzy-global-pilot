# Data-rights requests: workflow (DRAFT FOR COUNSEL)

Status: engineering draft. Not legal advice. Response times and legal scope are placeholders
marked `[COUNSEL TO VERIFY]`. Closes the engineering part of gap G7 in
`docs/44_COMPLIANCE_AND_JOURNEY_V016.md`; identity checks and nominated-person rights still need
counsel. Public wording: `site_legal.py` sections 7 and 10 (guardian page section 6).

Intake: the contact mailbox [CONFIRM: mailbox, monitored] (shown as `CONTACT_EMAIL` in
`site_content.py`), and the grievance officer [CONFIRM: name]. Most requests can be done by the
student in the app; the support route is for people who cannot sign in, guardians, and
institutes.

## 1. Request types and what exists in code

Each row was checked against the code at v0.19.1 (10 Nov 2026).

| Request | Self-service (signed in) | Code | Support route when self-service is not possible |
|---|---|---|---|
| Access / portability | Settings, "Download my data": `GET /v1/me/export` (JSON attachment, no password hash) | `app_routes.py` `export_me` -> `erasure.export_student` (schema-driven: every student-keyed table, the pseudonymous analytics rows, plus the skill profile) | No admin export command exists. Gap: an engineer must call `erasure.export_student(store, profiles, student)` by hand. Add a reviewed support script before launch |
| Correction | Settings, "Your details": `PATCH /v1/me` (name, country, exam, exam date) | `accounts.update_profile` | Email and birth year are not editable by design (`POST /v1/me/age` works once only). Manual correction route: gap G10; no tool exists |
| Erasure | Settings, "Erase account": `POST /v1/me/erase` with password and the text `ERASE MY DATA` | `erasure.erase_student`; `COVERAGE` lists each table, including `llm_usage` (AI usage), `item_reports`, `report_prefs`, `consent_log` and, by recomputing the pseudonym, `analytics_events`; paid checkouts are kept pseudonymised; the skill profile (database row or file) is deleted; `ai_spend` totals carry no student column and stay. `retention.purge_expired` deletes short-lived data automatically | No admin erase command exists; `erase_student` needs a store, profile store and pseudonym secret. Gap: add a reviewed support script. Erasure does not reach backups, logs or provider-held copies (`site_legal.py` section 6) |
| Withdraw marketing consent | Settings switch: `PUT /v1/me/consents {marketing_email:false}`; `GET /v1/me/consents` shows state | `marketing.Consents.set`; append-only `consent_log` | One-click `POST /v1/consents/unsubscribe {token}` (signed token, `Consents.unsubscribe_token`, for the footer of any future mail). No marketing mail is sent today; any sender must call `may_email` |
| Stop the weekly report e-mail | Settings switch: `PUT /v1/memory/weekly/email`; the e-mail is off unless the student opted in | `memory.py`, table `report_prefs` | One-click `POST /v1/memory/weekly/unsubscribe` from the link in each e-mail |
| Withdraw guardian approval | Student: `POST /v1/guardian/revoke` (signed in) | `guardian.revoke_by_student` | Guardian: `POST /v1/guardian/revoke {token}` using the link in the confirmation email (`revoke_by_token`). AI features switch off at once |
| Guardian: give or decline approval | n/a | `POST /v1/guardian/preview`, `/confirm`, `/decline` (single-use link, 7 days); student starts it with `POST /v1/guardian/request` | `GET /v1/guardian` shows status to the student |
| Guardian: see, download, correct or delete the child's data | No guardian login exists | None. The guardian page promises this by writing to the contact mailbox | Manual only: verify (section 2), then act through the child's account holder or by the support scripts above. Whether a guardian may direct this, and how disputes between parents are handled, is `[COUNSEL TO VERIFY]` |
| Password / account recovery (a precondition for many requests) | `POST /v1/auth/forgot`, `/reset`; `POST /v1/auth/password`; `POST /v1/auth/logout-all` | `app_routes.py`, `accounts.py` | Use these rather than support-side access |
| Objection / restriction | None | None | Manual by email; scope is `[COUNSEL TO VERIFY]` |
| Nominate another person (DPDP) | None | None | Not designed (G7) `[COUNSEL TO VERIFY]` |
| Institute pilot: remove a student from a roster | n/a | `whitelabel/roster.py` `RosterBook.forget` (refs and class codes only, outside the database) | The student's Prepzy account data is erased as above; the institute controls its own roster |
| Complaint | n/a | none | Grievance officer, section 4 |

No request tracking exists in code. Use the log in section 5.

Staff of the content management system (employees and contractors; `staff_users`, docs/48 section 8) are not
students and are outside this workflow: an admin manages their accounts in the CMS, and no export or erasure
tool exists for staff rows (`docs/compliance/OPEN_ITEMS.md` H5).

## 2. Identity verification before acting
Principle: do not give out or delete data on an unverified request; do not collect more data than
needed to verify. `[COUNSEL TO VERIFY: standard of verification and what may be requested]`

1. Signed-in request in the app: the session is the verification. Erasure also needs the password.
2. Email request from the account address: reply with a one-time confirmation link or code to that
   same address; act only after it is used. [CONFIRM: mechanism; none exists in code today]
3. Request from a different address, or the person cannot sign in: ask them to use password reset
   first. If that fails, ask for two non-sensitive facts held on the account (for example sign-up
   month, exam). Do not ask for ID documents unless counsel decides it is needed.
4. Guardian request: the guardian email must match the stored guardian email (shown only as a
   hint in the app) and the person must act through a link sent to it. Email-link control proves a
   mailbox, not parenthood (docs/44 G2) `[COUNSEL TO VERIFY: what evidence is enough]`.
5. Authorised agent (California etc.): written permission from the person plus verification of the
   person `[COUNSEL TO VERIFY]`.
6. Institute request about its own pilot data: from the named contact in the agreement.

Record what was checked in the log, not the documents themselves.

## 3. Handling steps
1. Log the request the day it arrives (section 5) and acknowledge it. Acknowledgement time: [COUNSEL TO VERIFY].
2. Verify identity (section 2). Clock rules while waiting for verification: `[COUNSEL TO VERIFY]`.
3. Check exceptions before acting: paid payment records are kept pseudonymised after erasure;
   backups and provider copies are not reached (`[COUNSEL TO VERIFY]` period); a legal hold.
4. Act through the route in section 1. For erasure, confirm with the response from the erase call
   (rows deleted per table) and keep that count, not the data.
5. Reply with what was done and what was not, and why, plus the complaint route.
6. Where a provider holds a copy (OCR/LLM, email, payments), ask them to delete if our contract
   requires it. `[COUNSEL TO VERIFY]`
7. Close the log entry.

## 4. Response times (placeholders)

| Request | Acknowledge | Respond / complete | Extension |
|---|---|---|---|
| Access, correction, erasure (India DPDP) | [COUNSEL TO VERIFY] | [COUNSEL TO VERIFY] | [COUNSEL TO VERIFY] |
| Access, rectification, erasure, portability (EU/UK GDPR) | [COUNSEL TO VERIFY] | [COUNSEL TO VERIFY] (docs/44 G7 mentions 30 days) | [COUNSEL TO VERIFY] |
| Know, delete, correct (California) | [COUNSEL TO VERIFY] | [COUNSEL TO VERIFY] (docs/44 G7 mentions 45 days) | [COUNSEL TO VERIFY] |
| Grievance (India) | [COUNSEL TO VERIFY] (`site_legal.py` section 10 shows 24-72 hours as a counsel placeholder) | [COUNSEL TO VERIFY] | |
| Withdraw consent | Immediate in product; email request [COUNSEL TO VERIFY] | | |

## 5. Request log template

| ID | Received (UTC) | Channel | Requester (role: student / guardian / agent / institute) | Subject account id (not name) | Type | Identity check done | Due date [per section 4] | Action taken | Exceptions applied | Completed (UTC) | Handled by | Reply sent |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | | |

Keep the log with the minimum personal data needed: account ids rather than names; delete entries
after [CONFIRM: retention period]. `[COUNSEL TO VERIFY]`

## 6. Gaps found while mapping
1. No admin tools for export, erasure or correction on behalf of a person who cannot sign in.
2. No guardian login or guardian-directed access, download or deletion.
3. No in-product request tracker or identity-confirmation code for email requests.
4. Objection/restriction and nominated-person rights have no route.
5. Backup and provider deletion propagation are undefined (G3).
