# v0.14 app UX, guardian consent, password reset, SSO, store readiness

> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

Branch `v14-ux`. Scope: `web/app.html` and its backend support. Not touched: `web/index.html`, `cartridges/`,
`offbank*.py`, `logic.py`, `english_*.py`, `CHANGELOG.md`, `README.md`, `release_record.json`, `HANDOFF_V013.md`.

## Changed

### 1. App UX (`web/app.html`, rewritten as one file; existing tests grep its source)
- **Design system**: tokens for colour, space, type, radius and tap size; light, dark (follows the system) and a manual
  override in Settings (`pz_theme`). Contrast of every text/border/focus pair is pinned in `tests/test_app_design.py`.
- **Stimuli**: one renderer (`stimulusHtml`, between `STIM:BEGIN/END`) used by practice, mocks and review. Handles
  `passage`, `cloze_passage`, `notes`, `reading_text` (blanks highlighted), `segmented_passage`, `matching`, `word_tiles`;
  tables and cross-text pairs embedded in passage text become real `<table>`s (scroll wrapper, captions, header scopes)
  and side-by-side cards. Defensive support for shapes not yet in the banks (`table`, `texts`, `figure` with same-origin or
  `data:` images only). Output is escaped; unknown shapes render nothing rather than crash.
- **Exam player**: passage/question split on wide screens, timer with hide option and announcements at 5 min and 1 min,
  flag for review, per-option cross-out (visual only), navigator dialog, "Check your work" screen before submit, break screen
  between sections, calculator chip ("Practice calculator available" / "No calculator in this section", only from the server's
  `tools`), practice calculator with a note that it is not the official one, reference sheet, keyboard shortcuts
  (Alt+arrows, Alt+F, Alt+G), unsaved-answer queue (survives reload, flushes on reconnect), leave guard.
- **Loading and empty states**: skeletons on every view, empty states with a next action (exams, skills, notebook, inbox,
  review).
- **One toast and one modal system** (`toast`, `modal`, `confirmDialog`, `showError`): focus trap, Esc, inert background,
  focus return. No browser `alert/confirm/prompt` (test-enforced).
- **Errors**: in-page table `#error-table` with an entry for every `errors.CODES` key plus UI-only conditions
  (`offline`, `timeout`, `unknown`, `photo_heic`, `sso_*`). 401 refreshes silently, then shows a non-dismissible
  re-login modal and returns to the same page after sign-in. 402 says when the allowance resets (local time); 429 says how long to wait; guardian
  consent, reader not configured, HEIC/unreadable photo, offline, 410 legacy and 5xx (one automatic retry for GETs, then a retry button) each have their own wording and action.
- **Confirm dialogs**: erase account (password plus typed phrase), end exam now ("abandon": submits remaining sections),
  withdraw guardian approval, sign out of all devices, leave an exam.
- **A11y and phones**: skip link, landmarks, route announcer and focus to the page heading, `aria-current`, `aria-pressed`,
  labelled controls, 44 px targets, reduced-motion and forced-colors rules. Checked at 360 px (no horizontal scroll on any view).
- **Test** `tests/test_app_error_table.py`: fails if a backend code (registry or any raise site) or an SSO reason has no UI
  entry, if an action has no handler, or if a code named in the page script is missing.

### 2. Guardian consent (commit 13e6d48 plus UI)
Request (emails a single-use 7-day link), preview, approve (name plus tick box, text version recorded with a hash),
decline, revoke (by the guardian's link or by the student), status in `/v1/me`. Student UI: banner on Today, panel in
Settings (`#settings/consent`), age page. Guardian UI: `#guardian/<token>` needs no account.

### 3. Password reset (commit 526178e plus UI)
Signed, single-use, 30-minute links; constant work for known and unknown addresses; identical reply; per-email and
per-IP limits; ends all sessions. UI: `#forgot`, `#reset/<token>` (token removed from the address bar), SSO-only accounts
can use it to set a first password.

### 4. SSO (commit c621699 plus UI)
Google and Apple, OIDC code flow with PKCE, RS256 signature via JWKS, `iss/aud/exp/nonce` checks, state and nonce held
server-side and bound to the browser by a cookie, one-time `#sso/<code>` hand-over. Off unless configured; buttons appear
only when `/v1/auth/sso/providers` says so. Links to an existing account only on a verified email. New SSO accounts have
no age, so they go through `#age` and the guardian gate before AI features.

### 5. Store readiness (web side, commit 7f4f692)
Manifest, service worker (never touches `/v1/`, allowlisted assets only), offline page, SVG plus PNG icons
(`scripts/build_pwa_icons.py --check`), `/.well-known/assetlinks.json` and `apple-app-site-association` (404 until configured), install
prompt in Settings with an iOS hint.

### Small backend changes
- `mocks.submit_section`: a submit at or after the server deadline (1 s tolerance, because `view()` rounds) is recorded
  as `timed_out`, so a client-triggered submit at 0:00 is still marked. **Merge risk**: other tracks may touch `mocks.py`.
- `/v1/me` adds `has_password` (false for SSO-only accounts).
- Intended edits to existing tests: `test_guardian_gates` CLASSIFICATION (new routes) and `test_erasure._populate` (new
  tables). Two consent-gate messages in the app changed their tail (the asserted prefixes are unchanged).

## Verified
Commands run from `/home/claude/wt-ux`:
- `python -m pytest -q` -> `575 passed in 107.78s` (baseline before this work: 460).
- New test files: `test_error_codes`, `test_password_reset`, `test_guardian_consent`, `test_sso`, `test_pwa`,
  `test_ux_backend`, `test_app_error_table`, `test_app_stimulus` (runs the renderer in node over every stimulus in the banks),
  `test_app_design`.
- Headless Chrome (playwright, real server, scripts in the session scratchpad, not committed), at 360x740 and 1280x800,
  light and dark. Results: no JS errors on any view; no horizontal overflow on 10 views; no unnamed controls; sign-up (adult and
  under-18), guardian approval in a second browser, reuse of a spent link, withdrawal, password reset end to end (including
  spent link and unknown email), 401 silent refresh, re-login modal with resume, offline banner and answer queue flush, 503 retry,
  500 retry panel, 402 modal with reset time, 429 wait, erase validation, SSO-only account (age page, no password panel, erase
  explanation), focus trap, skip link, theme persistence, a two-module SAT mock through break screen and client-timer expiry,
  end-exam, leave guard, all five English stimulus shapes in the split player.
- A bug found and fixed by this: the practice page's skill list threw into an "unexpected error" toast if you navigated away
  before it loaded.

## Assumed or open
- **Not verified against live providers**: Google and Apple endpoint URLs, JWKS shapes, Apple's client-secret and PKCE
  behaviour were written from memory and tested only against a fake provider. Verify with real credentials before enabling.
- **Email consent is not identity proof.** It shows control of a mailbox, not parenthood. Whether it satisfies DPDP, COPPA
  or other law is for counsel; the consent text (`consent.py`, version `2026-11-v1`) needs legal review.
- Sign-up still reveals whether an email exists (as before) and does not verify the email (pre-hijack risk is reduced by linking
  SSO only on provider-verified emails, not removed).
- SSO-only accounts need a password (via the reset email) before erasing or changing it; the app says so.
- Break screen: the server starts the next section's clock on the first view. The app shows the break before asking, but a page
  reload during the break fetches the view and starts the clock.
- Exam interface conventions (calculator availability, break rules, shortcut keys) are Prepzy's practice behaviour from the
  server config; none is claimed to match an official exam. To be verified against each official source before marketing.
- Alt+Arrow shortcuts override the browser's history shortcut inside the exam only; on macOS Option+arrow in text fields is left alone.
- PyJWT was not used; `cryptography` (optional extra `sso`) does RS256 and ES256.
- Fonts load from Google Fonts with a system fallback; self-host for a stricter privacy posture.
- No server "abandon" endpoint exists; "End exam now" submits sections one by one.

## Android (TWA) notes and Bubblewrap draft
Trusted Web Activity wraps the PWA; it needs HTTPS, a manifest, and Digital Asset Links. Steps: set `PREPZY_ANDROID_PACKAGE`
and `PREPZY_ANDROID_SHA256` (the Play app-signing key fingerprint, not the upload key) so `/.well-known/assetlinks.json` serves;
`npm i -g @bubblewrap/cli`; `bubblewrap init --manifest https://<host>/manifest.webmanifest`; `bubblewrap build`; upload the
AAB; Play requires a privacy policy URL, a Data safety form, and (for under-18 audiences) the Families policy review.
Draft `twa-manifest.json` (values to confirm):
```json
{"packageId": "app.prepzy.twa", "host": "<your-domain>", "name": "Prepzy Global", "launcherName": "Prepzy",
 "display": "standalone", "themeColor": "#1C2541", "navigationColor": "#1C2541", "backgroundColor": "#F6F8FB",
 "startUrl": "/?source=twa", "iconUrl": "https://<your-domain>/icons/icon-512.png",
 "maskableIconUrl": "https://<your-domain>/icons/icon-maskable-512.png", "enableNotifications": false,
 "minSdkVersion": 23, "signingKey": {"path": "./android.keystore", "alias": "prepzy"},
 "fallbackType": "customtabs", "orientation": "default", "appVersionName": "0.14.0", "appVersion": 1}
```
Payments: Google Play requires Play Billing for digital goods sold inside an app; web checkout (Razorpay/Stripe) inside the TWA
may conflict. Confirm current Play policy before shipping passes in the wrapper.

## iOS (Capacitor) wrapper plan
Wrap the same web build with Capacitor (`@capacitor/core`, `@capacitor/ios`); `server.url` pointing at production for the
first release, or bundle `web/` for offline. Needs: Apple developer account, bundle id (`PREPZY_IOS_APP_ID` for
`apple-app-site-association`), Associated Domains entitlement, launch screen, privacy manifest and nutrition labels.
App Review risks: a thin web wrapper can be rejected as "minimum functionality" (Guideline 4.2), so add native value
(push reminders, share sheet, offline mock). In-app purchase rules (3.1.1) apply to digital goods, so prep passes bought
inside the app may need StoreKit. **Sign in with Apple**: Apple requires offering it (or an equivalent privacy-preserving
login) when an app offers third-party social login such as Google (Guideline 4.8 as remembered; verify the current text).
This build offers both together or neither, which satisfies that rule; keep it that way. Kids Category / under-13 rules are
stricter; the product blocks under-13 from AI features but still allows an account, so decide the age rating deliberately.

## Environment variables
`PREPZY_PUBLIC_URL` (links in emails, SSO redirect base), `PREPZY_SMTP_HOST/PORT/USER/PASSWORD/SSL`, `PREPZY_MAIL_FROM`,
`PREPZY_ENV=production` (no dev mail log), `PREPZY_GOOGLE_CLIENT_ID/SECRET`, `PREPZY_APPLE_CLIENT_ID/TEAM_ID/KEY_ID/PRIVATE_KEY`,
`PREPZY_ANDROID_PACKAGE`, `PREPZY_ANDROID_SHA256`, `PREPZY_IOS_APP_ID`. SSO needs `pip install 'prepzy-check[sso]'`.

## Commits
- 2039e39 feat(app): UX overhaul of web/app.html - design system, exam player, stimuli, one toast/modal system, reset/guardian/SSO/age/install UI
- ec0d64b feat(mocks): a submit past the server deadline is recorded as timed out; /v1/me reports has_password
- 7f4f692 feat(pwa): manifest, service worker with safe caching, icons and store association routes
- c621699 feat(auth): Sign in with Google and Apple (OIDC code flow + PKCE), off unless configured
- 13e6d48 feat(consent): guardian consent flow so minors are no longer locked out
- 526178e feat(auth): password reset by signed, expiring, single-use link
- 3354b66 feat(api): stable machine-readable error codes on every error body
- 55286e0 docs: v0.13 handoff (vision, status, next steps)
- 302a4c6 feat(offbank): sum/product-of-roots extraction on by default
