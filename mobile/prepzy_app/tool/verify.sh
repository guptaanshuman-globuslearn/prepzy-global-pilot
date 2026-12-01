#!/usr/bin/env bash
# One command that proves the app builds and its tests pass. Needs Flutter (stable) on PATH. Run from mobile/prepzy_app.
set -euo pipefail
flutter --version
[ -d android ] || [ -d ios ] || flutter create --platforms=android,ios --org global.prepzy --project-name prepzy_app .
flutter pub get
flutter analyze --no-fatal-infos
flutter test --reporter expanded
flutter build apk --debug          # compiles every screen and widget; Android SDK required
echo "FLUTTER VERIFY: PASS"
