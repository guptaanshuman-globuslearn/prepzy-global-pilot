# 44. Compliance and journey, v0.16

> Historical record (v0.16, 10 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Status: engineering view for counsel. Nothing here is legal advice and the legal text on the website
stays "draft for counsel review". Article numbers are the engineer's best mapping and need checking.

## 1. What was tested

`tests/test_v16_journey.py` walks a student through the whole product with FastAPI `TestClient`,
once per `PREPZY_SIGNUP_MODE` (`verify`, `instant`): sign-up, email verification, sign-in (second
device), profile view and correction, goal, practice answer, Ask Prepzy message, mock start, writing
draft, notification preferences, marketing consent, export (every student-keyed table present, no
secrets), password change, password reset, and account deletion (zero rows in every student-keyed
table, access and refresh tokens dead, sign-in fails, skill-profile file gone). Further tests cover
marketing opt-in/withdrawal/unsubscribe, minors with guardian consent and withdrawal, under-13 and
unknown-age blocking, and retention of unfinished sign-ups.

Benchmark (how the test makers behave, used as the bar): ETS, College Board, GMAC, LSAC and IELTS
publish a candidate privacy notice at registration, say which vendors process data (proctoring,
scoring, payments), give access / correction / deletion contacts, state retention in years, treat
minors via guardian consent or age limits, and keep marketing email as a separate opt-in. Prepzy now
matches the notice, vendor list, correction, deletion and marketing points; it does not yet give
retention in the "years for score records" sense because it holds no score records, and it has no
inactivity expiry (gap G3).

## 2. Defects found and fixed

| # | Defect | Fix |
|---|--------|-----|
| D1 | `PATCH /v1/me` could change only exam and exam date: no way to correct name or country (right to correction), and `exam_date` could not be cleared, past dates and arbitrary exam strings were accepted | `Accounts.update_profile` validates name, country (ISO-2), exam, exam_date (today to +5 years, null clears); only fields sent change; email and birth year are not editable |
| D2 | Age rules disagreed. Sign-up, `/v1/me/age` and verified sign-up treated `year - birth_year < 18` as minor, while the AI gate and guardian page use the stricter "may be one year younger". A student born 2008 (17 or 18) signed up with no guardian email yet was blocked from AI with no sensible route | `consent.possibly_minor()` used by all three collection points |
| D3 | No marketing-email consent existed (and no place to record or withdraw one) | `marketing.py`, `consent_log` table, routes below |
| D4 | Privacy notice listed no subprocessors or cookie / storage detail, omitted the 30-day chat and sign-up retention rows (the code purges them), said "CONFIRM which fields are editable", had no grievance officer or breach wording, no CCPA/CPRA or FERPA text | `site_legal.py` rewritten sections 3, 4, 6, 7, 10-13; page rebuilt |
| D5 | `scripts/build_site.py` documented an `h3` block but did not render it | renderer added |
| D6 | `consent_log` needed a migration, erasure coverage and export | `migrations/0004_consent_log.sql`, `erasure.COVERAGE`, covered by the schema-driven export |

The journey itself found no break in erasure, export, session revocation, password change/reset or
sign-up modes; those paths held under test.

## 3. Routes added or changed

| Route | Purpose |
|-------|---------|
| `PATCH /v1/me` (extended) | name, country, exam, exam_date correction, 422 on bad input |
| `GET /v1/me/consents` | current marketing choice (default off), text and version; service email shown as not changeable |
| `PUT /v1/me/consents` `{marketing_email}` | grant or withdraw; grant refused (409 `consent_not_applicable`) for unknown age, under 13, or a minor without verified guardian consent; withdrawal always allowed |
| `POST /v1/consents/unsubscribe` `{token}` | signed one-click withdrawal for the footer of any future marketing mail; no sign-in, no expiry, rate limited |
| `app.html` Settings | "Your details" form and an "Email" marketing checkbox (two small panels) |

No marketing mail is sent today. Any sender must call `marketing.Consents.may_email(student)`.

## 4. Requirement matrix

| Requirement | Provision (to verify) | Where implemented | Test |
|-------------|----------------------|-------------------|------|
| Clear notice at collection, purposes, recipients | GDPR Art. 12-14; DPDP s.5; CCPA notice at collection | `site_legal.py` privacy sections 2-4, 6, 10 (built to `web/legal/privacy.html`) | `test_site.py` (draft banner, counsel tags, sync) |
| Subprocessor disclosure | GDPR Art. 13(1)(e), 28; DPDP s.8(2) | `site_legal.py` section 4 table | `test_site.py` |
| Cookie / local-storage disclosure | ePrivacy Art. 5(3); PECR r.6 | `site_legal.py` "Cookies and browser storage" | `test_site.py`; `test_pwa.py` (no API data cached) |
| Retention limits stated and enforced | GDPR Art. 5(1)(e); DPDP s.8(7) | `retention.py` constants feed the notice; purge loop | `test_retention.py`, journey retention test |
| Access and portability | GDPR Art. 15, 20; DPDP s.11; CCPA right to know | `GET /v1/me/export`, `erasure.export_student` (schema driven) | journey (all tables), `test_erasure.py` |
| Correction | GDPR Art. 16; DPDP s.12; CPRA correction | `PATCH /v1/me`, `Accounts.update_profile` | journey profile block |
| Erasure | GDPR Art. 17; DPDP s.12; CCPA deletion; COPPA parental deletion | `POST /v1/me/erase`, `erasure.erase_student`, `COVERAGE` guard | journey deletion, `test_erasure.py` |
| Consent is separate, optional, default off | GDPR Art. 7, ePrivacy Art. 13; DPDP s.6 | `marketing.py`, `/v1/me/consents` | journey, marketing tests |
| Withdrawal as easy as giving | GDPR Art. 7(3); DPDP s.6(4) | `PUT /v1/me/consents`, unsubscribe token, guardian revoke | marketing tests, guardian tests |
| Consent evidence | GDPR Art. 7(1); DPDP s.6 | `consent_log` (append-only), `guardian_consents` (text hash, ip hash) | `test_guardian_consent.py`, journey export order |
| Children: verifiable parental consent, no AI for under 13 | COPPA 16 CFR 312; DPDP s.9; GDPR Art. 8 | `consent.py` (one rule), `guardian.py`, gates in `app_routes.py`/`api.py` | `test_guardian_gates.py`, `test_guardian_consent.py`, journey minor and under-13 |
| No tracking or ad targeting of children | DPDP s.9(3)-(4); COPPA | no analytics or ads in code; notice states it | `test_security.py`/CSP tests (no third-party scripts) |
| Security of processing | GDPR Art. 32; DPDP s.8(5) | scrypt, rotating tokens, rate limits, enumeration-proof sign-up | `test_auth_lifecycle.py`, `test_v15_hardening.py`, `test_password_reset.py` |
| Breach notification wording | GDPR Art. 33-34; DPDP s.8(6) | `site_legal.py` section 11 | `test_site.py` (text only; no runbook in code) |
| Grievance officer | DPDP s.8(10); IT Rules | `site_legal.py` section 10 (name to fill in) | `test_site.py` |
| CCPA/CPRA: no sale or sharing, no discrimination, agent | Cal. Civ. Code 1798.100-.135 | `site_legal.py` section 7 | text only |
| FERPA (institutes) | 20 U.S.C. 1232g | `site_legal.py` section 12: no institute records are accepted | text only |

## 5. Gaps left for counsel and the business

- G1. Names and facts in `[CONFIRM]` tags: grievance officer name, a monitored mailbox, company
  CIN and address, the LLM, OCR, email and hosting vendors and their regions.
- G2. Legal bases per purpose (GDPR Art. 6) and whether learning-record processing for under-18s
  needs verifiable parental consent before any use, not only before AI features (DPDP s.9, COPPA).
  Email-link approval proves mailbox control, not parenthood; no stronger method exists.
- G3. Inactivity expiry for dormant accounts and for Talk it through conversations (currently kept
  until erasure). Backup retention and deletion propagation to providers.
- G4. International transfers: DPDP s.16, GDPR Chapter V SCCs / UK addendum, Art. 27 representative,
  DPO or Significant Data Fiduciary assessment.
- G5. Marketing email: wording is ours; the marketing sender, List-Unsubscribe headers, and
  jurisdictional rules for 16-17 year olds are not built. PECR soft opt-in is deliberately not used.
- G6. The AI gate treats someone who may be exactly 18 (birth year 2007 in 2026, see `consent.py`) as needing
  guardian consent, wider than DPDP's under-18; fail-closed, product decision to narrow.
- G7. Rights-request workflow and response times (30 days GDPR, 45 days CCPA) are manual by email;
  nominated-person rights (DPDP s.14) and identity checks are not designed.
- G8. Breach runbook and the 72-hour regulator notification process do not exist as documents.
- G9. Cookie banner: none shown on the claim that all storage is strictly necessary; confirm.
- G10. Birth year is not editable by design; a genuine mistake needs a manual support route.
