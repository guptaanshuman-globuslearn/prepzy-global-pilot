# Android notes

Generate the platform folder once (see ../README.md), then apply these settings.

- **Application id:** `com.globuslearn.prepzy` (placeholder; change it in `android/app/build.gradle` before the first
  store upload, it cannot be changed afterwards).
- **Minimum SDK:** 23 (Android 6.0). `flutter_secure_storage` with encrypted shared preferences needs 23.
  In `android/app/build.gradle`: `minSdkVersion 23` (or `minSdk = 23` in the Kotlin DSL).
- **Target / compile SDK:** whatever the installed Flutter stable template sets; keep it current for Play.
- **Permissions: INTERNET only.** `android/app/src/main/AndroidManifest.xml` must contain
  `<uses-permission android:name="android.permission.INTERNET"/>` and no other `uses-permission`. No camera, no
  microphone, no storage, no location, no notifications. (The handwriting pad is phase 2 and is a placeholder.)
- **Opening links** (Terms, Privacy, account deletion on the website): `url_launcher` needs this inside
  `<manifest>` (Android 11+ package visibility):

  ```xml
  <queries>
    <intent>
      <action android:name="android.intent.action.VIEW"/>
      <data android:scheme="https"/>
    </intent>
  </queries>
  ```
- **Backups:** set `android:allowBackup="false"` on `<application>` so the encrypted token store is not restored onto
  another device without its key.
- **Cleartext HTTP:** leave it off (default). The API base must be `https://`. For a local test against
  `http://10.0.2.2:8000` use a debug-only network security config, never in release.
- **Release signing:** create an upload keystore outside the repository; never commit it or its passwords.
- **Build:** `flutter build appbundle --release --dart-define=PREPZY_API_BASE=https://...`
