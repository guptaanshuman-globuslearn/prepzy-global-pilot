# Flutter app: run it for real on your Mac (about 45 minutes the first time)

Flutter cannot be installed in the cloud workspace, so the app has never been compiled. These steps are the only way to find out. Do them in order and send me the output of step 6 (or the first red error).

1. **Install the tools.** Xcode from the App Store (open it once, accept the licence), then in Terminal: `brew install --cask flutter android-studio`. Open Android Studio once and let it install the Android SDK. Then run `flutter doctor` and fix anything it marks with a red cross (it prints the fix).
2. **Unzip the project** (the latest `prepzy-global` zip on your Mac) and `cd prepzy-global/mobile/prepzy_app`.
3. **Run the one-command check:** `bash tool/verify.sh`. It runs `flutter pub get`, `flutter analyze`, `flutter test` and `flutter build apk --debug`. A pass ends with `FLUTTER VERIFY: PASS`.
4. **If it stops with an error,** copy the last 40 lines of output to me. Do not try to fix it yourself. I fix it and send a new zip.
5. **Run it on a phone simulator against a server.** The app needs a server address. For a local test: in another Terminal tab, from the project root, run `docker compose up` (see the hosting sheet), then in `mobile/prepzy_app` run `flutter run -d "iPhone 15" --dart-define=PREPZY_API_BASE=http://localhost:8000`. For the pilot server use its https address instead.
6. **Smoke path to try by hand (5 minutes):** create an account, sign in, start a practice question, answer it, open Check my working and type one line, submit, open Progress. Screenshot each screen and note anything that looks wrong, is cut off, or crashes.
7. **Send me:** the step 3 output, the step 6 screenshots, and the phone model/simulator you used.

Not in scope yet: App Store / Play Store submission, in-app payments (store billing rules apply; do not sell passes in the app until reviewed), push notifications.
