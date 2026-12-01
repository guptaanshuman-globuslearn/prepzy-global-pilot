# iOS notes

Generate the platform folder once (see ../README.md), then apply these settings.

- **Bundle identifier:** `com.globuslearn.prepzy` (placeholder; set it in Xcode, Runner target, Signing).
- **Minimum iOS version:** 13.0 (`platform :ios, '13.0'` in `ios/Podfile`, and the Runner deployment target).
- **Permissions: none.** Do not add any `NS...UsageDescription` key to `Info.plist`: the app uses no camera, photo
  library, microphone, location, contacts or tracking. Network access needs no key. Do not add
  `NSAppTransportSecurity` exceptions; the API base must be `https://`.
- **No App Tracking Transparency prompt:** there is no advertising or analytics SDK.
- **Keychain:** `flutter_secure_storage` uses the Keychain. Default accessibility is fine
  (`first_unlock`); the token is not shared with other apps.
- **Opening links:** `url_launcher` opens https links in Safari without any `LSApplicationQueriesSchemes` entry.
- **Signing and capabilities:** none beyond the default. No In-App Purchase capability (the app sells nothing), no
  Push Notifications, no Associated Domains in this release.
- **Build:** `flutter build ipa --release --dart-define=PREPZY_API_BASE=https://...`
