# WhatsApp phone verification through AiSensy (20 Nov 2026)

Status: built and tested against a fake provider only. **No call to AiSensy has been made, because no AiSensy key exists yet.** The AiSensy request shape below follows AiSensy's published reference, with one field (`buttons`) that the public pages do not document; see section 3 and the first-live-test checklist in section 9.

Owner decision: the app is hosted on DigitalOcean (docs/HOSTING_DIGITALOCEAN.md) and uses AiSensy to send a one-time code by WhatsApp, to verify a student's phone number. Verification is **optional by default**. `PREPZY_REQUIRE_PHONE_VERIFY=1` makes it a condition of the AI features.

## 1. How it works

1. A signed-in student opens Settings, "Verify your WhatsApp number" (or lands on the same step right after sign-up or sign-in when the server requires it).
2. They type the number with its country code, tick the consent box (section 7), and press "Send code on WhatsApp".
3. The server checks the limits (section 4), makes a 6 digit code, stores only a salted keyed hash of it, and asks AiSensy to send the approved authentication template with the code.
4. The student types the code. On a match the account gets `phone_verified_at`, a keyed hash of the number and a masked copy (`+91*******210`). `GET /v1/me` then reports `phone_verified: true`.
5. If `PREPZY_REQUIRE_PHONE_VERIFY=1`, every AI gate (photo checking, handwriting review, the tutor, essay feedback, Ask Prepzy AI replies) answers 403 `phone_required` until then. Practice and mock exams stay open. The gate is `consent.student_status` returning `needs_phone`, so every place that already tests for `allowed` fails closed; it can never lift an age or guardian block.

Files: `src/prepzy_check/whatsapp_otp.py` (service, providers), `whatsapp_routes.py` (routes), `migrations/0030_whatsapp_verify.sql`, `web/app.html` (block between `BEGIN WHATSAPP-VERIFY` and `END WHATSAPP-VERIFY`), tests `tests/test_whatsapp_otp.py` and `tests/e2e/test_e2e_whatsapp_verify.py`.

### API

| Route | Body | Reply |
|---|---|---|
| `POST /v1/auth/phone/send` | `{"phone": "+91 98765 43210", "consent": true}` | `{"sent": true, "masked": "+91*******210", "expires_in": 600, "resend_after": 60, "code_digits": 6}` (or `{"sent": false, "already_verified": true}`) |
| `POST /v1/auth/phone/verify` | `{"code": "123456"}` | `{"verified": true, "masked": "+91*******210", ...}` |
| `DELETE /v1/auth/phone` | none | forget the verified number |
| `GET /v1/me` | none | adds `phone_verified`, `phone_masked`, `phone_verify_required` |

All need a signed-in student. The code is never in any reply, log or error. Error codes (each has UI text in `web/app.html`): `phone_invalid` 422, `phone_consent_required` 422, `phone_rate_limited` 429 (with `retry_after` and `reason` of `cooldown`, `daily` or `burst`), `phone_send_failed` 503, `phone_code_wrong` 422 (with `attempts_left`), `phone_code_expired` 410, `phone_code_locked` 429, `phone_taken` 409, `phone_required` 403 (an AI route while the gate is on).

## 2. What was researched (20 Nov 2026) and what it showed

| Source | What it established |
|---|---|
| AiSensy API reference, https://aisensy.com/docs/api-docs/api-reference-docs/ and https://aisensy.com/tutorials/api-reference-docs | Endpoint `POST https://backend.aisensy.com/campaign/t1/api/v2`. Body fields: `apiKey` (required, from Manage, API Key), `campaignName` (required, the API campaign must be **Live**), `destination` (required, number with country code; `+` format for non-Indian numbers; numbers that cannot be resolved default to +91), `userName` (required), `source`, `media`, `templateParams` (array of strings; its length must equal the template's parameter count or the request is rejected), `tags`, `attributes`. A new number creates a contact in AiSensy. Success is HTTP 200; no body schema is given. One AiSensy page (https://aisensy.com/docs/api-docs/api-reference-docs/) lists the older path `/campaign/t1/api` without `/v2`; the owner's brief and the tutorials page say `/v2`, which is the default here and can be changed with `AISENSY_URL`. |
| AiSensy wiki, authentication templates, https://wiki.aisensy.com/en/articles/11501833-how-to-create-and-automate-the-authentication-whatsapp-template-messages (same text at https://aisensy.com/tutorials/how-to-create-and-automate-the-authentication-whatsapp-template-messages) | Create under Manage, Template Message, New: category **Authentication**, type Text, one language, name in lowercase letters, numbers and underscores. A sample code is entered (it is only a sample). Optional "OTP expiration" warning of 0 to 90 minutes and a "do not share this code" security message, both recommended. Under Interactive actions the sample code goes in the **Copy Code** field. The body is preset and cannot be edited after submission. Approval usually takes 15 seconds to 2 minutes, at most 24 hours ("Sync Status" refreshes it). Then create an API Campaign (Campaigns, Launch, API Campaign), pick the approved template, set it live, and use **Test Campaign** to see the script: the code goes in `templateParams` **and** again as a string in the button parameter's text field. |
| AiSensy wiki, API campaigns, https://wiki.aisensy.com/en/articles/11501891-how-to-setup-whatsapp-api-campaigns-in-aisensy | Prerequisites (verified WhatsApp Business API account, an approved template); the API key is generated on the Developer page and "must be stored privately"; it can be regenerated. |
| AiSensy blog, https://m.aisensy.com/blog/how-to-send-otp-messages-on-whatsapp/ | Same flow; advises 5 to 10 minute expiry and "implement retry and rate-limiting logic" (no numbers). |
| Meta, copy-code authentication templates, https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/authentication-templates/copy-code-button-authentication-templates/ | Authentication templates: optional `add_security_recommendation` ("For your security, do not share this code."), optional `code_expiration_minutes` from **1 to 90** shown in the footer, a Copy code button (label up to 25 characters; the default label is localised, "Copy code" in English). When sending, the one-time password appears **twice**: once as the body text parameter and once as the URL-button parameter (`sub_type` `url`, `index` `0`). The password is at most 15 characters. URLs, media and emoji are not allowed in authentication templates. |
| Third-party connector, https://github.com/samarthmishra46/Gokwick_AiSensy_Connector (unofficial; used only as a hint) | Sends `buttons` in the WhatsApp Cloud API shape with index 0, and says that shape is not in AiSensy's public reference. Classifies failures by status: 429 and 5xx transient, 401 and 403 credentials, 400 and 404 rejected, and a 2xx with `"success": false` as a failure. |

**Not found in any public AiSensy page, so not claimed anywhere in the code or the UI:** rate limits, an error-code catalogue, a response body schema, the exact `buttons` shape for AiSensy, and the price of authentication messages. AiSensy points to a Postman collection (https://www.postman.com/aisensy/workspace/aisensy/collection/8053852-582f6603-c702-4cf0-bff5-0186128cff1d) for examples; it could not be read from the build workspace. The code therefore classifies failures by HTTP status only and never relies on a provider message.

## 3. What the AiSensy provider sends

```json
{
  "apiKey": "<AISENSY_API_KEY>",
  "campaignName": "<AISENSY_CAMPAIGN_NAME>",
  "destination": "+919876543210",
  "userName": "Prepzy student",
  "source": "prepzy-phone-verify",
  "templateParams": ["123456"],
  "buttons": [{"type": "button", "sub_type": "url", "index": 0,
               "parameters": [{"type": "text", "text": "123456"}]}]
}
```

- `userName` is a constant. AiSensy requires a name; no real student name is sent (data minimisation).
- `buttons` is the Copy code button parameter in the WhatsApp Cloud API shape. AiSensy's public reference does not document it. **Compare it with the script that "Test Campaign" shows for your template** and, if AiSensy's script differs, change `AiSensyProvider.payload()` to match. `AISENSY_COPY_CODE_BUTTON=0` sends `templateParams` only.
- The key goes only over https (the provider refuses any other `AISENSY_URL`), with no redirects followed, a 10 second timeout and no automatic retry (a retry could double-send; the student can press resend).
- Failures map to `ProviderError(kind)`: 401/403 `auth`, 429 and 5xx and network errors `transient`, other non-2xx and a 2xx with `"success": false` `rejected`, a bad URL `config`. The student only ever sees "We could not send the WhatsApp message just now". The log holds the kind, the masked number and nothing else (no key, no body, no full number, no code).

## 4. Security rules and where they are tested

| Rule | Value | Test |
|---|---|---|
| Code | 6 digits from `secrets.randbelow` (a CSPRNG), leading zeros kept | `test_codes_are_six_digits_and_vary_including_leading_zeros` |
| Storage | only `HMAC-SHA256(key, "code" | salt | student | phone_hash | code)`, per-row random 128-bit salt, key derived from `PREPZY_AUTH_SECRET` with its own label | `test_nothing_secret_is_stored`, `test_the_same_code_hashes_differently_for_different_salts` |
| Compare | `hmac.compare_digest` on the hashes | in `verify()` |
| Expiry | 10 minutes | `test_code_expires_after_ten_minutes`, `test_code_valid_just_before_expiry` |
| Attempts | 5 per code, counted before the guess is judged; the fifth wrong guess retires the code | `test_wrong_code_counts_down_and_five_wrong_codes_lock_the_code` |
| Single use | one conditional `UPDATE ... WHERE consumed_at IS NULL`, so two racing requests cannot both win; a new code retires every older one | `test_a_code_works_once_replay_fails`, `test_single_use_holds_when_two_requests_race`, `test_a_new_code_retires_the_old_one` |
| Resend cooldown | 60 seconds, per number and per account | `test_resend_cooldown_is_sixty_seconds`, `test_cooldown_applies_to_the_number_across_accounts` |
| Daily cap | 5 sends in a rolling 24 hours, **per number, per client address and per account** | `test_five_sends_per_number_per_day`, `..._per_ip_per_day_...`, `..._per_account_...` |
| Burst cap | 20 send requests per address per hour and 40 verify requests per 15 minutes, counted even when refused | `test_the_route_throttles_bursts_from_one_address` |
| Number | E.164 only (`+` then 8 to 15 digits, first digit not 0); no country is guessed | `test_e164_normalisation`, `test_bad_numbers_are_refused` |
| One number, one account | a number verified on one account cannot be verified on another (unique keyed hash); the check happens only after the code is proven, so it cannot be used to probe who has which number | `test_a_number_verified_elsewhere_is_refused` |
| Fail closed | no provider, provider error or any exception: the new code is retired, the student gets a generic 503, the failed send costs them nothing against the limits | `test_no_provider_configured_fails_closed`, `test_provider_errors_fail_closed_and_cost_nothing` |
| No leaks | the code is not in any reply or log; the number appears in logs only masked | `test_logs_never_hold_the_code_or_the_full_number`, `test_aisensy_failures_log_no_key_no_number_no_body` |
| No dev shortcut | the fake provider is only ever set in code; no environment variable selects it | `provider_from_env` returns the AiSensy provider or nothing |

Notes for operators:
- The per-address caps use `request.client.host`. Behind the DigitalOcean load balancer set `PREPZY_TRUSTED_PROXIES` correctly or every student shares one address and the per-address cap of 5 a day will lock out the school. A shared campus network or a household behind one NAT address can legitimately hit 5 a day; if that proves too tight, raise `MAX_SENDS_PER_DAY` for the address in `whatsapp_otp.py` after reviewing the abuse risk (each send costs money).
- Counters are database rows, so they hold across several app instances and restarts.
- Rotating `PREPZY_AUTH_SECRET` changes the keyed hashes: pending codes stop working (students ask again) and an already verified number no longer collides with a newly typed one in the one-number-one-account check. Verified status itself is kept.
- A student who erases their account frees the number and removes the counters keyed to their account. A person could therefore sign up, erase and repeat to reset the per-account and per-number counters; the per-address cap and the burst cap still apply, and erasure needs the password.

## 5. Data held, export, erasure and retention

| Where | What | Erasure | Export | Retention |
|---|---|---|---|---|
| `accounts.phone_hash` | keyed HMAC pseudonym of the verified number | the account row is deleted | redacted (a server-keyed value of no use to the student) | while the account lives; the student can remove it (`DELETE /v1/auth/phone`) |
| `accounts.phone_masked`, `phone_verified_at` | `+91*******210`, when verified | deleted with the account | included | as above |
| `phone_otps` | per code sent: salted code hash, keyed number and address hashes, masked number, status, times, attempts | `erasure.COVERAGE["phone_otps"] = DELETE` | included without hashes and salts (`EXPORT_REDACT`) | `retention.PHONE_OTP_DAYS = 2` (deleted two days after sending; they double as the limit counters, and the longest limit window is 24 hours) |
| `consent_log` | purpose `whatsapp_verify`: granted, when, text version | deleted with the account | included | as the existing consent log |

The full number is never stored by Prepzy; it exists in memory for the single provider call. **It is stored by AiSensy and Meta** (section 7). Tests: `tests/test_erasure.py` (schema-driven coverage guard, populated with a `phone_otps` row), `test_export_shows_the_masked_number_and_no_hashes_then_erasure_removes_everything`, `test_retention_purges_old_codes_only`.

## 6. Configuration

Add to the host's secret store and environment (`.env.example` is generated from `src/prepzy_check/config.py`; `PYTHONPATH=src python -m prepzy_check.config example > .env.example`):

| Variable | Secret | Default | Purpose |
|---|---|---|---|
| `AISENSY_API_KEY` | **yes** | unset | The API Campaign key from AiSensy (Manage, API Key). Never in the repo, chat or logs. |
| `AISENSY_CAMPAIGN_NAME` | no | unset | The Live API campaign linked to the approved authentication template; must match exactly. |
| `AISENSY_URL` | no | `https://backend.aisensy.com/campaign/t1/api/v2` | https only. |
| `AISENSY_COPY_CODE_BUTTON` | no | `1` | `0` drops the `buttons` field if AiSensy rejects it for your template. |
| `PREPZY_REQUIRE_PHONE_VERIFY` | no | `0` | `1` makes verification a condition of the AI features. |

The production start-up check (`python -m prepzy_check.config check`) fails when only one of the key and the campaign name is set, when the URL is not https, when the key looks like a placeholder, and when `PREPZY_REQUIRE_PHONE_VERIFY=1` is set without both (no student could ever verify, so the AI features would be off for everyone). With the key unset and the gate off, the verify button answers "could not send" (fail closed) and nothing else changes.

## 7. Template wording to submit for approval, and consent (DPDP and WhatsApp opt-in)

### The template (Authentication category)

In AiSensy: Manage, Template Message, New.

| Field | Value |
|---|---|
| Category | Authentication |
| Template type | Text |
| Language | English (a Hindi version can be added later as a second template; each template holds one language) |
| Name | `prepzy_phone_otp` (lowercase, numbers, underscores) |
| Sample code | `123456` (only a sample) |
| Security message ("do not share") | on |
| OTP expiration | `10` (matches the 10 minute validity in the code) |
| Interactive action | Copy Code, sample `123456`; button label "Copy code" |

The body of an authentication template is fixed by WhatsApp and cannot be edited, so there is no free wording to write or get wrong. It will read:

> *123456* is your verification code. For your security, do not share this code.
> This code expires in 10 minutes.
> [Copy code]

(The wording is set by WhatsApp: only the security sentence is quoted from Meta's documentation; the first words and the expiry line are WhatsApp's standard forms as I understand them, not read from a page; check the exact text in the AiSensy template preview before you submit. It carries no brand name, no link, no emoji and no media, which authentication templates may not have.) The Prepzy name is not in the message; the student knows why it arrives because they just asked for it. If product wants the brand visible, that needs a Utility template, which is a different category with different rules and cost; do not try to add it to this one.

### Consent and opt-in, in the product

- **Before sending**, the student ticks a box that reads: "I agree that Prepzy sends one WhatsApp message with a verification code to this number, through AiSensy, a WhatsApp Business messaging provider. The number is used only to verify it is mine." The server refuses to send without `consent: true` (422 `phone_consent_required`) and records the grant in `consent_log` (purpose `whatsapp_verify`, text version `2026-11-wa-v1`, time). Change the wording only by adding a new version in `whatsapp_otp.py` and `web/app.html` together.
- This is **WhatsApp opt-in**: Meta's policy expects a business to have the recipient's permission before messaging them on WhatsApp. The box is that permission, for this one verification message. It is not permission for marketing: any later WhatsApp message beyond verification needs its own, separate opt-in and a separate template category. Nothing else is sent today.
- The student types the number themselves, so they are asking for the message. They can stop at any time by not entering the code, and can remove the verified number in Settings.

### Notes for the lawyer (DPDP Act 2023 and general)

These are engineering notes, not legal advice; the Terms and Privacy Notice are still drafts for counsel (docs/HOSTING_PILOT_PACKAGE.md).
1. **Privacy Notice must be updated before launch** to say: a mobile number is collected for verification, why, who receives it (AiSensy, as a processor; Meta/WhatsApp), how long it is kept, and how to remove it. This change has **not** been made to `site_legal.py`; the owner or counsel must approve the wording first.
2. **AiSensy keeps the number.** AiSensy creates a contact for a number it has not seen (their documentation). Prepzy erasure deletes Prepzy's data only. **When a student erases their account or asks for their data to be deleted, someone must also delete that contact in the AiSensy dashboard (Contacts)** and the owner should add that step to the erasure procedure. This is not automated and is not verified. Meta also processes the message under its own terms.
3. **Data processor agreement and cross-border transfer.** AiSensy and Meta process the number outside Prepzy's control; check AiSensy's data processing terms and where it hosts data. DPDP allows transfers unless a country is restricted by notification; counsel to confirm.
4. **Minors.** DPDP treats under-18s as children and needs verifiable parental consent. The tick box is the student's own consent. For students under 18 the existing guardian flow governs the AI features; sending a WhatsApp code to a minor's own phone is a processing of a child's data. The conservative choice is to leave `PREPZY_REQUIRE_PHONE_VERIFY` off for students whose guardian approval is not recorded, or to have counsel confirm that a one-time verification message needs no separate parental consent. The code does not special-case minors today (a possible under-13 stays blocked from AI by the age rule whether or not a number is verified).
5. **Purpose limitation and minimisation.** The number is used only for verification; `userName` sent to AiSensy is a constant; the number is stored as a keyed hash plus a masked copy; codes are hashed and deleted after two days.
6. **Why verify at all.** A verified number reduces duplicate and throw-away accounts and gives a second channel for account recovery in future. The product does not use the number for anything else, and the gate is off by default; if the pilot does not need it, leave it off.

## 8. Costs and limits you should know

- Authentication messages are billed by Meta through AiSensy per message. The price was not found in the pages read; check your AiSensy plan and Meta's current rate card for India before turning the gate on for everyone. The caps in section 4 bound the spend per number, address and account (5 a day each) and the burst caps bound a single address.
- Delivery needs the number to be an active WhatsApp account. A student without WhatsApp cannot verify; with the gate on they keep practice and mocks but not the AI features, so decide that deliberately.

## 9. Exact steps for the owner

In AiSensy (https://aisensy.com, the dashboard of the account that will own the number):
1. Have a **verified WhatsApp Business API account** and number on AiSensy (the pre-requisite in their API campaign guide).
2. Manage, Template Message, New. Create the authentication template exactly as in section 7 (name `prepzy_phone_otp`, English, Authentication, Text, security message on, OTP expiration 10, Copy Code with sample 123456). Submit it, press Sync Status, and wait until it shows **Approved** (seconds to 24 hours).
3. Campaigns, Launch campaign, **API Campaign**. Name it (for example `prepzy_phone_otp`), select the approved template, and set the campaign **Live**.
4. Open **Test Campaign** for that campaign and read the generated script. Check three things against section 3: the endpoint path (`/campaign/t1/api/v2`), that the code is in `templateParams`, and the shape of the button parameter. If the button shape differs from ours, tell the developers before the live test (or set `AISENSY_COPY_CODE_BUTTON=0` if the template accepts the body parameter only).
5. Manage, API Key: generate the **API Campaign key**. Put it in the DigitalOcean secret store as `AISENSY_API_KEY`. Do not paste it in chat or email. If it ever was, regenerate it in AiSensy.
6. Set `AISENSY_CAMPAIGN_NAME` to the campaign name from step 3. Leave `AISENSY_URL` unset unless AiSensy's script shows a different one.
7. Leave `PREPZY_REQUIRE_PHONE_VERIFY` at `0` for the first live test. After it works, decide whether to set it to `1`.
8. Ask counsel to approve the Privacy Notice and Terms wording for the phone number (section 7, note 1) and agree the AiSensy contact-deletion step (note 2).

First live test (not done yet; needs the key):
1. Deploy with the key set, the gate off. Run `python -m prepzy_check.config check`.
2. Sign in as a test student, open Settings, enter **your own** WhatsApp number, tick the box, send. Expect the message within seconds, with a Copy code button.
3. Confirm the 6 digits in the message match what verifies; confirm one wrong code shows "4 tries left"; confirm a resend within 60 seconds is refused.
4. Check the application logs: they must show only the masked number and never the code (`whatsapp otp sent to +91*******210`).
5. If AiSensy answers with an error, the log line is `whatsapp otp not sent to <masked>: <kind> (http <status>)`. 401/403: wrong key or key not allowed; 400/404 or `rejected`: campaign not Live, wrong campaign name, template not approved, or `templateParams`/button mismatch (try `AISENSY_COPY_CODE_BUTTON=0`); 429/5xx/`transient`: AiSensy or Meta side, try again.
6. Only then set `PREPZY_REQUIRE_PHONE_VERIFY=1` if wanted, and re-run the sign-up flow once.

## 10. Known gaps

- No live AiSensy call has been made; the exact AiSensy `buttons` shape, the response body and AiSensy's real error behaviour are unverified (section 2).
- AiSensy contact deletion on erasure is manual (section 7).
- The Privacy Notice has not been updated.
- The marketing site and CMS do not show the phone number or its status; only the student sees the masked number in Settings.
- No SMS fallback. If WhatsApp is unreachable, the student cannot verify.
