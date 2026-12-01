# Personal-data breach runbook (DRAFT FOR COUNSEL)

Status: engineering draft. Not legal advice. Every legal deadline, threshold or duty below is
marked `[COUNSEL TO VERIFY]`; none is stated as settled. Placeholders in `[CONFIRM: ...]` must be
filled by the business. Closes gap G8 in `docs/44_COMPLIANCE_AND_JOURNEY_V016.md` only once counsel
has reviewed it and the roles are named. The public wording is in `site_legal.py` section 11.

A personal-data breach here means any loss, theft, unauthorised access, disclosure, alteration or
destruction of personal data we hold or process (accounts, learning records, guardian-consent
records, payment references, essays, tutor and Ask Prepzy chats, question reports with their
free-text notes, per-call AI usage records, pseudonymous analytics events, staff accounts of the
content management system, and, in an institute pilot, pseudonymous rosters and class results).

## 1. Roles

| Role | Person | Backup | Does |
|---|---|---|---|
| Incident lead | [CONFIRM: name] | [CONFIRM: name] | Owns the incident, keeps the log, calls the severity |
| Engineering lead | [CONFIRM: name] | [CONFIRM: name] | Contains, preserves evidence, restores |
| Legal / privacy contact | [CONFIRM: name; counsel firm] | [CONFIRM: name] | Decides who must be notified and signs notices |
| Grievance officer / DPO (if any) | [CONFIRM: name] | [CONFIRM: name] | Regulator and data-subject contact |
| Communications | [CONFIRM: name] | [CONFIRM: name] | Sends approved notices; support mailbox |
| Institute contacts (pilots) | [CONFIRM: per institute, from the agreement] | | Receives processor notice |
| Approver for regulator notices | [CONFIRM: director name] | [CONFIRM: name] | Final sign-off |

Contact sheet (keep a copy outside our own systems): [CONFIRM: phone numbers, out-of-hours route].

## 2. Phases

### 2.1 Detect and report
Sources: provider alerts (hosting, email, OCR/LLM, payments), `/metrics` and `/readyz`
(`observability.py`) anomalies, AI spend alerts (`ai_cost.py`), unexpected entries in the staff
audit log (`cms_audit`: sign-ins, failures, staff and content changes), error logs, a user or guardian report to the contact mailbox, a
researcher report, a lost laptop or leaked key. Anyone who suspects a breach tells the incident lead
at once, with: what was seen, when, where. Do not investigate alone or delete anything.
The clock for any duty below may start when we become "aware"; record the time of awareness
in the log. `[COUNSEL TO VERIFY: when awareness is deemed to begin]`

### 2.2 Contain
- Revoke exposed credentials and keys (`PREPZY_AUTH_SECRET` rotation signs every student out and
  invalidates stored staff second factors, so each staff member then needs
  `python -m prepzy_check.cms_admin reset-totp`; `PREPZY_ADMIN_TOKEN` and `PREPZY_METRICS_TOKEN`;
  provider API keys; tenant API keys for the white-label API: replace the `key_sha256`).
- A compromised staff account: an admin deactivates it or resets it in the CMS (both revoke its
  sessions); review its entries in `cms_audit` and the revisions it authored or approved.
- Disable the affected feature or route; isolate the host; stop a leaking export or job.
- Keep evidence: snapshot logs and affected disks before changes; note commands run.
- Do not wipe data or logs that may be needed.

### 2.3 Assess (target: first assessment within [CONFIRM: internal target, e.g. 12 hours])
Record in the incident log:
1. What happened, how, and whether it is still happening.
2. Which data: tables (see `erasure.COVERAGE` for the list of student-keyed tables and
   `erasure.NOT_STUDENT_DATA` for the rest, which includes the staff tables), fields, whether
   passwords (scrypt hashes), tokens, guardian emails, payment references, essays or chats.
3. How many people, which countries, and how many are under 18 (guardian consent applies) or
   under 13.
4. Whether the data was encrypted or hashed so it is unreadable; whether it was actually accessed,
   or only exposed.
5. Which parties are affected as controller: Prepzy (consumer app) or an institute (pilot, where we
   are the processor).
6. Risk to people: low / likely risk / high risk (identity theft, harm to a minor, exposure of
   essays or chats). `[COUNSEL TO VERIFY: risk thresholds per regime]`
Output: a written decision on each row of the table in section 3, made by legal/privacy contact.

### 2.4 Notify
Follow section 3 for who and when. Notices are drafted by communications and signed off by the
legal contact and the approver. Content to include (check against each regime):
what happened, when, what data, likely consequences, what we did, what people can do (for example
change the password; Settings, then sign out of every device), and a contact. For under-18s, notify
the guardian as well. For pilots, notify the institute first and give them what they need to meet
their own duties. Use the app notification system and email; do not put sensitive detail in
subject lines.

### 2.5 Review (within [CONFIRM: e.g. 14 days] of closure)
Root cause, timeline, what worked, fixes with owners and dates, whether the privacy notice, the
retention table (`retention.py`), the subprocessor list or contracts need changing, and a test that
would have caught it. Keep the incident log and the notification decisions (including a decision not
to notify, with reasons) for [CONFIRM: period]. `[COUNSEL TO VERIFY: record-keeping duty]`

## 3. Notification duties by regime (all `[COUNSEL TO VERIFY]`)

| Regime | Who is notified | Deadline / threshold as we understand it (unverified) | Notes for us |
|---|---|---|---|
| India, DPDP Act 2023 and Rules | The Data Protection Board of India and each affected Data Principal | Duty to intimate on a personal-data breach; the Rules set the form and timing, and our draft text assumes 72 hours for the Board `[COUNSEL TO VERIFY]` | We are the data fiduciary for the consumer app. Which breaches trigger it, and whether the Act is in force for us on the incident date, `[COUNSEL TO VERIFY]` |
| India, CERT-In Directions (28 April 2022) and IT Act | CERT-In | Reporting of listed cyber-security incidents within a short fixed period of noticing them (commonly cited as 6 hours); log retention and clock-sync requirements also exist `[COUNSEL TO VERIFY]` | Which of our incidents are in scope, and the reporting channel, `[COUNSEL TO VERIFY]`. Keep system logs long enough to comply `[COUNSEL TO VERIFY]` |
| EU GDPR (if we have EU users) | Lead supervisory authority; affected individuals if high risk | Authority within 72 hours of awareness unless unlikely to risk people; individuals "without undue delay" if high risk (Art. 33-34) `[COUNSEL TO VERIFY]` | Whether we are in scope, lead authority and Art. 27 representative are open (G4) |
| UK GDPR / DPA 2018 (if UK users) | ICO; individuals if high risk | Same shape as EU: 72 hours to ICO `[COUNSEL TO VERIFY]` | Separate from the EU filing |
| As processor for an institute (pilot) | The institute (controller / data fiduciary) | "Without undue delay"; the agreement should set a number of hours `[COUNSEL TO VERIFY]`. Template placeholder: [CONFIRM: hours] | See `docs/pilot/PILOT_AGREEMENT_TEMPLATE.md`. The institute notifies its regulator and families unless the agreement says otherwise |
| US, California | Affected California residents; the Attorney General above a size threshold | Statute (Civ. Code 1798.82) asks for disclosure "in the most expedient time possible and without unreasonable delay"; recent amendments and a 500-resident AG threshold are cited `[COUNSEL TO VERIFY]` | Applies if we hold California residents' covered data (name with identifiers, account credentials) |
| US, other states | Residents; state AG / regulators in some states | All states have a statute; definitions, deadlines (some fixed days) and thresholds differ `[COUNSEL TO VERIFY]` | Counsel to supply a state matrix if we have users there |
| COPPA (US, children under 13) | FTC rules require reasonable security; no standalone breach-notice clause is known to us `[COUNSEL TO VERIFY]` | Under-13s are blocked from AI features and a guardian is required for under-18s; still treat child data as higher risk | Under-13 accounts exist for practice only (see `consent.py`) |
| FERPA (US schools / institutes) | The school, per its contract and state law | FERPA itself is not known to us to set a breach-notice deadline; contracts and state student-privacy laws may `[COUNSEL TO VERIFY]` | Applies only if an institute sends education records. The current product accepts none (`site_legal.py` section 12) |
| Payment providers | Stripe / Razorpay | Their terms may require notice of an incident touching payment data `[COUNSEL TO VERIFY]` | We hold no card numbers; only references |
| Insurers / lenders / customers | Per policy and contract | `[CONFIRM: cyber-insurance policy notice period, if any]` | |

## 4. Templates (fill, counsel approves)

Individual notice: "On [date] we found that [what]. It involved [data]. It did not involve [data
not affected]. We have [action]. You can [steps]. Contact [grievance contact]. We are sorry."

Institute notice: "Incident [id] affecting your pilot data: [pseudonymous student references,
classes, what fields]. Awareness time [UTC]. Actions taken [..]. We will update you by [time]."

## 5. Incident log (one per incident)

| Field | Entry |
|---|---|
| Incident id / title | |
| Time first seen; time we became aware (UTC) | |
| Reporter and how | |
| Systems and data involved | |
| People affected (count, countries, minors) | |
| Containment actions and times | |
| Regime-by-regime decision (notify / not, who decided, when, why) | |
| Notices sent (to whom, when, by whom) | |
| Root cause and fixes | |
| Closed on / reviewed on | |

## 6. Drill
Run a tabletop drill before the first institute pilot and then every [CONFIRM: interval]: pick a
scenario (leaked tenant API key; exposed export file; misconfigured backup) and walk sections 2-3.
