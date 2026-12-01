# Compliance open items (single checklist)

Collected from `docs/44_COMPLIANCE_AND_JOURNEY_V016.md` (gaps G1-G10, requirement matrix) and every
`[CONFIRM]` / `[COUNSEL]` marker in `src/prepzy_check/site_legal.py` (line numbers as of v0.19.1; the file has
not changed since the list was first written, and they will drift as the owner pastes final text), plus the
company constants in `site_content.py` and items created by the institute pilot kit. Section H lists facts
added by later releases that the legal draft does not reflect. Nothing here states a company fact; where a fact is missing
it is listed as needed. Owner = business / engineering; Counsel = lawyer decision.

Legend: [ ] open. "Who": **O** owner supplies the fact, **C** counsel decides, **O+C** both.

## A. Company and contact facts

| # | Where | Needed | Who |
|---|---|---|---|
| A1 | `site_legal.py` L37 (privacy s1); `site_content.py` `COMPANY_CIN` (L42) | Confirm the company registration number (CIN) is correct and may be published; it is marked `[COUNSEL] confirm before publishing` in code | O (+C) |
| A2 | `site_legal.py` L37, L259, L510; `site_content.py` `COMPANY_ADDRESS` (L43) | Confirm the registered address | O |
| A3 | `site_legal.py` L40, L257, L363, L377, L432, L435, L510; `site_content.py` `CONTACT_EMAIL` (L44) | Confirm `contact@prepzy.ai` exists and is monitored; decide whether a separate dedicated grievance address is needed | O |
| A4 | `site_legal.py` L258 (privacy s10) | Name and designation of the Grievance Officer | O (+C on whether required) |
| A5 | `site_legal.py` L41-44, L264 (privacy s1, s10) | Whether a Data Protection Officer is required; whether processing children's data could make us a Significant Data Fiduciary | C |
| A6 | `site_legal.py` L45-46, L264 | If serving EU/UK: whether an Art. 27 representative is needed; lead supervisory authority; name any DPO / representative (docs/44 G4) | C |
| A7 | `site_legal.py` L435-437 (refund s6) | Name the grievance officer for consumer complaints; acknowledgement and resolution times under the E-Commerce Rules 2020 | C |
| A8 | `site_legal.py` L260-261 (privacy s10) | Acknowledgement and resolution times for grievances ("24-72 hours" is a placeholder) | C |

## B. Vendors, subprocessors, transfers

| # | Where | Needed | Who |
|---|---|---|---|
| B1 | `site_legal.py` L116, L128-131 (privacy s4 and table) | Which language-model provider is used (Anthropic or OpenAI) and its region | O |
| B2 | `site_legal.py` L132-133 | Whether the OCR provider (Mathpix) is enabled; region | O |
| B3 | `site_legal.py` L134-139 | Stripe region; sign-in providers (Google/Apple) live or not; their regions | O |
| B4 | `site_legal.py` L140-143, L122 | Email delivery (SMTP) provider name and region; hosting, database and backup providers and regions | O |
| B5 | `site_legal.py` L70 | Whether Google/Apple sign-in is live | O |
| B6 | `site_legal.py` L95 | Confirm no analytics or third-party scripts are added before launch | O |
| B7 | `site_legal.py` L118-119, L146-148, L480-481 | No-retention and no-training terms are in signed contracts or enforceable provider terms before any child's data is sent; status of each | O+C |
| B8 | `site_legal.py` L121, L134-137, L146 | Classify each provider as controller or processor (Stripe, Razorpay, Google/Apple, others) | C |
| B9 | `site_legal.py` L481-482 | Confirm account identifiers (email, name) are not sent to the AI provider | O (engineering) |
| B10 | `site_legal.py` L171-173 (privacy s5); docs/44 G4 | International transfers: DPDP s.16 restricted countries, GDPR Chapter V (SCCs, UK addendum), what to say per provider | C |
| B11 | `site_legal.py` L338 (terms s7) | Confirm live payment configuration (Razorpay India, Stripe elsewhere) | O |

## C. Legal bases, children, consent

| # | Where | Needed | Who |
|---|---|---|---|
| C1 | `site_legal.py` L106-111; docs/44 G2 | Legal basis per purpose (GDPR Art. 6; DPDP grounds); whether any consent must be separate; confirm the "no tracking of children" wording against DPDP s.9(3)-(4) and COPPA; confirm a skill profile is not prohibited monitoring | C |
| C2 | `site_legal.py` L240-246, L462-463, L471-474, L484-492; docs/44 G2 | Whether email-link guardian approval is enough or a stronger verifiable method is needed (DPDP Rules token, small card transaction, signed form, video call); whether minors must be blocked from the whole app until consent exists; whether to accept under-13s at all; acceptable age assurance | C |
| C3 | `site_legal.py` L447-448, L467-468 | Thresholds by country and which law governs on conflict; the two "Allowed [COUNSEL]" rows | C |
| C4 | `site_legal.py` L489-490, L507-508; docs/44 G2 | Review consent text version 2026-11-v1; per-purpose consent; language versions | C |
| C5 | `site_legal.py` L491-492 | Evidence needed that the guardian is the child's parent or lawful guardian; handling disputes between parents | C |
| C6 | `site_legal.py` L293-295 (terms s2) | How a guardian accepts the terms for a minor (Indian Contract Act) | C |
| C7 | docs/44 G6 | Product decision whether to narrow the AI gate for people who may be exactly 18 (currently fail-closed) | O+C |
| C8 | docs/44 G5 | Marketing email: sender, List-Unsubscribe headers, rules for 16-17 year olds are not built; PECR soft opt-in deliberately not used | O+C |
| C9 | `site_legal.py` L167-169; docs/44 G9 | Confirm no cookie/consent banner is needed under ePrivacy/PECR; consent first if analytics are added | C |
| C10 | `site_legal.py` L316-321 (terms s5) | Wording of the exam-cheating clause | C |

## D. Retention and deletion

| # | Where | Needed | Who |
|---|---|---|---|
| D1 | `site_legal.py` L198-199; docs/44 G3 | Inactivity expiry period for dormant accounts and Talk it through chats (e.g. 24 months, warn by email?) | O+C |
| D2 | `site_legal.py` L201-202 | Retention period and fields for paid payment records kept after erasure, per country | C |
| D3 | `site_legal.py` L205-206; docs/44 G3 | Backup retention period; deletion propagation to providers | O+C |

## E. Rights, security, breach

| # | Where | Needed | Who |
|---|---|---|---|
| E1 | `site_legal.py` L221-231 (privacy s7) | CCPA/CPRA thresholds, notice-at-collection wording, "sensitive" categories; scope of objection/restriction; DPDP nominee right; identity checks; response times | C |
| E2 | `site_legal.py` L230-231 | Complaint routes (Data Protection Board once constituted; EU/UK authority) | C |
| E3 | docs/44 G7; `docs/compliance/DATA_RIGHTS_WORKFLOW.md` | Response times (30 days GDPR and 45 days CCPA are the engineer's recollection, unverified); identity-check standard; nominated-person design; build support scripts for export/erasure/correction when the person cannot sign in | C (times, checks); O (scripts) |
| E4 | docs/44 G10 | Manual support route for birth year / email correction | O+C |
| E5 | `site_legal.py` L254-255, L270-273; docs/44 G8 | Breach duties and timelines (DPDP Rules, GDPR Art. 33, US state laws, CERT-In); who signs off notices; the draft text says "within 72 hours ... as the law requires" for the Data Protection Board, which counsel must confirm or change; a written runbook exists as a draft (`docs/compliance/BREACH_RUNBOOK.md`) but roles are unfilled | C; O (roles) |
| E6 | `docs/compliance/BREACH_RUNBOOK.md` s1 | Name every role, backup, out-of-hours contact | O |
| E7 | `site_legal.py` L277-279 (privacy s12); docs/44 matrix | FERPA position and a data-processing agreement template; the notice says no institute records are accepted, which is changed by the pilot kit (see G) | C |
| E8 | `site_legal.py` L281-282 | Notice and re-consent mechanics for material changes, and for children's accounts | C |

## F. Terms, refunds, commercial

| # | Where | Needed | Who |
|---|---|---|---|
| F1 | `site_legal.py` L289 | Clickwrap mechanics and record of acceptance | C |
| F2 | `site_legal.py` L326-327 | Licence scope; confirm we do not train our own or any provider's models on student content | O+C |
| F3 | `site_legal.py` L339-340 | Tax (GST etc.), tax-inclusive prices, invoicing, currency conversion disclosures, price display rules | C |
| F4 | `site_legal.py` L346-347 | Notice and unused paid days on termination | C |
| F5 | `site_legal.py` L350-352 | Liability exclusion and cap, consumer-law carve-outs (India, EU, UK) | C |
| F6 | `site_legal.py` L354-356 | Courts or arbitration and seat; mandatory consumer rights outside India; ODR notices | C |
| F7 | `site_legal.py` L359-360 (terms s12) | B2B terms, DPA, service levels, what accuracy statements may be made to institutes | C |
| F8 | `site_legal.py` L372-376 | Refund promise is marked "RECOMMENDED DEFAULT, confirm before publishing" (7 days, limits, one per 12 months) | O |
| F9 | `site_legal.py` L411-413 | Confirm each refund-rights row per launch market; EU/UK checkout consent wording and withdrawal form; GST/VAT display | C |
| F10 | `site_legal.py` L417, L420, L425 | Policy choices: partial refunds, restoring access after a won dispute, typical refund timing | O |

## G. Created by the institute pilot kit

| # | Where | Needed | Who |
|---|---|---|---|
| G1 | `site_legal.py` L124-125, L275-279; `site_content.py` (the "For institutes" fact and FAQ answer); `docs/12_WHITE_LABEL.md` | These texts say institutes send no student records and the API holds no student data. A pilot where institute students use the student app and the institute sees class aggregates (small-cell suppressed) with pseudonymous references changes that picture. Decide the wording and the roles (institute as controller, Prepzy as processor) before the first pilot | C |
| G2 | `docs/pilot/PILOT_AGREEMENT_TEMPLATE.md` | Counsel to review and complete the whole template: parties, term, fees, controller/processor terms, minors' consent responsibility, deletion, breach notice hours | C; O (commercial terms) |
| G3 | `whitelabel/roster.py` | Roster files hold pseudonymous refs and class codes outside the database, so they are not in `erasure.py` / `retention.py`. Decide retention and where they live in production | O+C |

## H. Facts added since this list was written that the legal draft does not reflect

Found by comparing the code at v0.19.1 (10 Nov 2026) with the draft text in `site_legal.py`, which was last
changed before these features existed. Each row states what the code does; what the notice should say is for
the owner and counsel.

| # | Fact in the code | Where | Draft text it touches | Who |
|---|---|---|---|---|
| H1 | First-party product analytics exist: allow-listed server-side events under an HMAC pseudonym, adult accounts only, kept 396 days (13 months), deleted on erasure and included in the export (migration 0008, table `analytics_events`) | `analytics.py`, `retention.py` `ANALYTICS_EVENT_DAYS`, `erasure.py` | `site_legal.py` L94-95 and L167-169 say no analytics identifiers are set and that consent must come first if analytics are added (items B6, C9) | O+C |
| H2 | Per-call AI usage rows (student, feature, tokens, cost) are deleted after 90 days; daily spend totals without a student column are kept (migration 0007, tables `llm_usage`, `ai_spend`, `ai_cost_alerts`) | `ai_cost.py`, `retention.py` `LLM_USAGE_DAYS` | `site_legal.py` L196-199 lists "AI usage counters" as kept while the account exists | O+C |
| H3 | Question reports ("Report a problem") store a free-text note per student; closed reports are deleted 180 days after resolution, open ones are kept until resolved; deleted on erasure (migration 0005, tables `item_reports`, `item_status`, `item_audit`; the last two hold no student id) | `reports.py`, `retention.py` `ITEM_REPORT_CLOSED_DAYS` | The retention table in privacy section 6 has no row for reports | O+C |
| H4 | Weekly learning-memory report: in-app, and by e-mail only after opt-in, with one-click unsubscribe (migration 0006, table `report_prefs`, deleted on erasure) | `memory.py`, `memory_routes.py` | The notice does not describe this e-mail; item C8 covers marketing mail only | O+C |
| H5 | CMS staff data exists: staff accounts (`staff_users`: e-mail, name, role, password hash, encrypted TOTP secret, last sign-in), sessions and a lockout log (deleted one day after expiry), and an audit log and content history that are kept for the life of the content (migration 0009). No student identifier is in any CMS table. Staff are employees or contractors, not students, so the student data-rights routes do not cover them | `cms_auth.py`, `retention.py` `STAFF_SESSION_GRACE_DAYS`, `STAFF_LOGIN_FAILURE_DAYS`, docs/48 section 8 | No staff privacy notice or retention decision exists; docs/48 marks the audit retention `[CONFIRM retention with counsel]` | O+C |
| H6 | The CMS can route each AI feature to Anthropic or OpenAI per feature, so both providers can receive student content at the same time (migration 0010; no student data in those tables) | `ai_routing.py`, docs/48 section 9 | Items B1 and B7 assume one language-model provider | O+C |
