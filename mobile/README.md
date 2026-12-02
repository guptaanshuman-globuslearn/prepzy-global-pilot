# Prepzy mobile (Flutter)

The app is in `prepzy_app/`: a thin native client over the Prepzy API. The server decides every verdict; the app sends
what the student typed and shows the reply. Full details: `prepzy_app/README.md`.

## Run

```bash
cd mobile/prepzy_app
flutter pub get
flutter run --dart-define=PREPZY_API_BASE=https://YOUR-API-HOST
#   optional: --dart-define=PREPZY_WEB_BASE=https://YOUR-WEBSITE-HOST   (Terms, Privacy; defaults to the API base)
flutter test
flutter analyze
```

The API base URL is a build setting (`PREPZY_API_BASE`), never hard-coded. Without it the app shows a "no server
address" screen. On the Android emulator the host machine is `10.0.2.2`.

App id: `ai.prepzy.global` (Android and iOS). Built with Flutter 3.50.1.

## What is built

- Sign up, sign in, accept updated terms, settings (sign out, delete account), Today.
- Practice (open exams only: SAT Math, GRE Quant, GMAT Quant; the rest show "coming soon").
- Check my working (typed lines) and My mistakes.
- After a check that proves a line wrong: **Fix this line** (POST `/v1/learning/mistakes/{mid}/repair`), then a
  **Fresh question** for the named mistake (POST `.../next` and `.../answer`), the same routes as the web.

## What is not built

- Store builds: no signing keys, no Play or App Store setup, no release build made. Only `flutter build web` has been
  run, as a compile proof (this machine has no Android SDK and no full Xcode).
- Not run on a device or emulator, and not run against a live server.
- Handwriting and photo input, the tutor, hints in the fix loop, mock exams, purchases (the website sells passes).
- `package:flutter/material.dart` is deprecated in Flutter 3.50 in favour of `package:material_ui`; the move is not
  done (it shows as info-level analyzer notes only).
