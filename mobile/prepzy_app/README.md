# Prepzy mobile app (Flutter, first release)

A thin native client over the existing Prepzy FastAPI backend: sign in, practise, check typed working, see mistakes.
The server decides everything that matters (correctness, limits, consent, which exams are open); the app only sends
what the student typed and shows the server's reply.

Scope of this release (owner decisions):

- Native screens, not a WebView. Android and iOS.
- Open exams only: SAT Math, GRE Quant, GMAT Quant. Everything else is shown as "coming soon".
- No purchase screens, no Razorpay, no Stripe, no store billing. If the server answers 402 (free allowance used, or a
  paid feature) the app shows a plain message that says passes are bought on the Prepzy website.
- Handwriting pad: phase 2. A labelled placeholder is shown; nothing is recorded, read or sent.
- "Code decides correctness": the app never grades. It prints the server's verdict.
- Checker V2, handwriting reading and the tutor are off: no screen depends on them.
- No analytics SDKs. Student text is never logged or printed (a test fails if `print` or `debugPrint` appears in `lib/`).

## Layout

```
pubspec.yaml, analysis_options.yaml
lib/
  main.dart            wiring (providers), reads --dart-define values
  app.dart             MaterialApp, light/dark theme, AuthGate (sign-in / accept terms / app)
  config.dart          PREPZY_API_BASE (required), PREPZY_WEB_BASE (optional, defaults to the API base)
  theme.dart           cream #FAF9F5, ink #1F1E1B, accent #1E3A6E, highlight #F7DC6B; 48 dp minimum targets
  repository.dart      one method per API call (see the table below)
  api/                 api_client.dart (401 refresh, 403 legal redirect, Retry-After), api_exception.dart,
                       token_store.dart, secure_kv.dart (flutter_secure_storage wrapper)
  models/              auth, me, practice, check, mistake, exams
  state/               app_state.dart, practice_controller.dart, check_controller.dart, mistakes_controller.dart
                       (Provider + ChangeNotifier)
  screens/             sign_in, sign_up, accept_terms, home_shell, today, practice, check, mistakes, settings,
                       coming_soon
  widgets/             common (TwoPane, ChoiceButton, ErrorPanel, MathText), exam_picker, password_field,
                       handwriting_placeholder
  util/                math_text.dart (port of web mathText), validators, drafts, links, countries, json
test/                  unit and widget tests, math_text_goldens.json, support/fake_server.dart
tool/gen_math_goldens.js   regenerates the goldens from web/app.html with node
android_notes/NOTES.md, ios_notes/NOTES.md
```

State management: Provider (`ChangeNotifier`). No code generation.

## Set up

The `android/` and `ios/` folders were generated on 1 Dec 2026 with Flutter 3.50.1 (`flutter create
--platforms=ios,android .`, lib/ and pubspec untouched). App id: `ai.prepzy.global` (Android applicationId and
namespace, iOS bundle id). Android manifest: INTERNET only, `allowBackup="false"`, https VIEW query for url_launcher.

```bash
cd mobile/prepzy_app
flutter pub get
```

## Run

```bash
flutter pub get
flutter run --dart-define=PREPZY_API_BASE=https://YOUR-API-HOST
# optional: the host that serves the website pages (Terms, Privacy, account deletion); defaults to the API base
#   --dart-define=PREPZY_WEB_BASE=https://YOUR-WEBSITE-HOST
```

Without `PREPZY_API_BASE` the app shows a one-line "this build has no server address" screen. The base URL is never
hard-coded. On the Android emulator the host machine is `10.0.2.2`; use https for anything but a throwaway debug build.

## Test

```bash
flutter test
flutter analyze
node tool/gen_math_goldens.js        # only when mathText in web/app.html changes
```

Tests: API client with a fake HTTP client (bearer, 401 refresh, session end, 403 `legal_reaccept_required`,
Retry-After, offline, error envelope), `mathText` goldens (44 pairs produced by the real JavaScript function under
node), sign-up validation and the sign-up screen (terms required, research off by default, guardian field under 18),
the legal-reaccept redirect through the whole app, practice and check controllers (retry keys, drafts, no purchase flow),
accessibility checks (48 dp, semantics labels, 200 percent text, reduced motion, two-pane breakpoint), and wording
checks (no "OCR", "ink", "transcription" or "cannot_prove" in strings; no analytics or billing packages).

## Build

```bash
flutter build apk --release        --dart-define=PREPZY_API_BASE=https://YOUR-API-HOST
flutter build appbundle --release  --dart-define=PREPZY_API_BASE=https://YOUR-API-HOST
flutter build ipa --release        --dart-define=PREPZY_API_BASE=https://YOUR-API-HOST
```

App id: `ai.prepzy.global`. Store signing and store builds are not set up yet.

## Where each API call is used

Based on `docs/08_API_AND_WEB.md` and the route code (`src/prepzy_check/app_routes.py`, `api.py`).

| Method and path | Repository method | Screen / state | Based on |
|---|---|---|---|
| POST `/v1/auth/signup` (needs `accept_terms`; optional `research_consent`, `birth_year`, `guardian_email`, `country`) | `signUp` | sign_up_screen | app_routes.py:476, SignUp model :96; docs section "Round 3 additions" |
| POST `/v1/auth/signin` | `signIn` | sign_in_screen | app_routes.py:563 |
| POST `/v1/auth/refresh` | ApiClient `_doRefresh` | automatic on 401 | app_routes.py:688 |
| POST `/v1/auth/logout` | `signOutOnServer` | settings sign out | app_routes.py:700 |
| GET `/v1/me` | `me` | AppState.refreshMe (start, after sign-in, after accepting terms) | app_routes.py:735 (`legal.required`, `consent.state`, `entitlement`) |
| POST `/v1/me/legal` | `acceptLegal` | accept_terms_screen; research switch in settings | app_routes.py:762 |
| POST `/v1/guardian/request` | `requestGuardianApproval` | Today and Settings banner for under 18 | app_routes.py:808 |
| GET `/v1/platform` (public) | `platform` | exam choice, coming-soon list | api.py:560 |
| POST `/v1/practice/sessions` | `startPractice` | practice_controller.start | app_routes.py:964 |
| GET `/v1/practice/sessions/active` | `activeSessions` | resume an unfinished set | app_routes.py:1064 |
| GET `/v1/practice/sessions/{sid}/next` | `nextQuestion` | practice question | app_routes.py:980 |
| POST `/v1/practice/sessions/{sid}/answer` (idempotent: same answer replays with `replayed: true`) | `answer` | practice submit | app_routes.py:1004; docs "Answering twice" |
| GET `/v1/practice/sessions/{sid}/summary` | `summary` | end of a set | app_routes.py:1069 |
| GET `/v1/cartridges/{id}/questions?q=&limit=` (text and choices only) | `bankQuestions` | Check my working, question picker | api.py:699; docs section 4 |
| POST `/v1/check` (typed lines, `attempt_key` for safe retries) | `check` | Check my working | api.py:715, CheckBody :75; docs section 4 |
| POST `/v1/me/erase` (password confirms; erases the account and its data) | `eraseAccount` | settings, Delete account dialog (in-app, as the stores require) | app_routes.py |
| GET `/v1/learning/mistakes?cartridge=` | `mistakes` | My mistakes; finds the record a check opened | app_routes.py:1756 |
| POST `/v1/learning/mistakes/{mid}/repair` (`working`; 409 `nothing_to_repair` / `repair_unavailable`) | `repairLine` | Fix this line | api.py:1135 |
| POST `/v1/learning/mistakes/{mid}/next` | `fixNext` | Fresh question | app_routes.py:1834 |
| POST `/v1/learning/mistakes/{mid}/answer` (`item_id`, `response`, optional `working`) | `fixAnswer` | Fresh question | app_routes.py:1861 |

Error envelope `{detail, code}` (docs section 3, `errors.py`): 401 leads to one refresh then sign-in; 403
`legal_reaccept_required` (consent.py:196 to 269) opens the accept-updated-terms screen from any call; 402
`quota_exceeded` / `paid_feature` show a plain message (no purchase button); 429 and 503 `service_unavailable`
honour `Retry-After` for calls that are safe to repeat.

"History": the docs list `/v1/history`, but it returns mock exams only (app_routes.py:1514). Practice history in this
release is "continue your set" (`/practice/sessions/active`) plus the end-of-set summary.

## Notes on behaviour

- **Maths text:** `lib/util/math_text.dart` is a line-for-line port of `mathText` (web/app.html:632). Question text,
  choices, explanations and the student's own lines go through it for display only.
- **Drafts:** typed answers and working are kept in memory and, per account and question, in secure storage, labelled
  "Saved on this device". They are removed at sign-out. If a session simply expires (refresh fails) the drafts stay so
  the student can sign in again and find them.
- **Under 18:** sign-up asks for a guardian email when `current year - birth year - 1 < 18` (same rule as
  `consent.possibly_minor`), explains that AI features stay off until the guardian approves, and hides the research
  choice (the server refuses research consent for a possible minor). Today and Settings offer "Email my parent or
  guardian", which calls POST `/v1/guardian/request`.
- **Reduced motion, text scaling, targets:** layouts scroll and wrap at large text sizes, every tap target is at least
  48 dp, headings and choices carry semantic labels, the server's feedback is placed above the question on phones so a
  screen reader reaches it first.
- **Phone and tablet:** `LayoutBuilder` switches the shell between a bottom bar and a side rail at 720 dp, and screens to
  two panes at 840 dp.

## Not verified (needs a real build)

Everything below was written without a Flutter or Dart compiler. Files were syntax-checked with a Dart grammar parser
(no parse errors) and every import was checked against files that exist, but nothing has been compiled, analysed or run.

- `flutter pub get` resolution: dependency versions in `pubspec.yaml` are sensible caret ranges, not confirmed against
  the Flutter version you install. Run `flutter pub upgrade --major-versions` only deliberately.
- `flutter analyze` and `flutter test`: expect small fixes (deprecated members, lint infos, a test finder that needs
  adjusting). In particular `SemanticsFlag`, `Color` and `DropdownButtonFormField.value` APIs move between Flutter
  releases.
- The `mathText` Dart port has not been executed. The golden file is real (generated from the JavaScript original), but
  the Dart regular expressions have not been run against it. Run `flutter test test/math_text_test.dart` first.
- All widget tests, layout at tablet widths, 200 percent text overflow, dark-mode contrast and focus order.
- TalkBack and VoiceOver behaviour (labels are set; reading order and the live-region announcements are untested).
- `flutter_secure_storage` on both platforms (Android encrypted shared preferences, iOS Keychain), including reading
  tokens after an app update and `readAll` for clearing drafts.
- Opening links with `url_launcher` (including the Android `<queries>` entry) and the website anchors `/#forgot` and
  `/#settings`.
- Play and App Store review (see risks in the hand-off note).
- Any real call to a running backend: the models were written from route code, never run against live JSON.


## Added 19 Nov 2026
- Practice shows the question's figure (geometry, graph, chart) from the server's SVG data URI with its text description and data table (`widgets/figure_card.dart`, package `flutter_svg`). The Check bank browser still lists only text-only questions.
- Account deletion is in the app (Settings, password, `POST /v1/me/erase`), not a link to the website.
- Two reviews fixed token-refresh races (a brief offline moment no longer ends the session; one shared refresh), stale-response bugs, secure-storage errors and a table-crash in figures. The Dart tests and harnesses ran under a real Dart SDK for the logic and networking; **no screen has been compiled with Flutter**.
- Store review risk (decision needed): the plan text says passes are "bought on the Prepzy website". Apple 3.1.1 and Google Play payments policy may reject that wording in store builds.
