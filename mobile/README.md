# Mobile

This directory contains the Flutter and Dart mobile application for doctors and patients.

The current app includes account registration/sign-in and email-based password
recovery, doctor credential submission,
patient doctor discovery, patient-doctor connection requests and decisions, and
appointment scheduling, text chat, and text health records. Patients can add
and view records; connected doctors can read them while the connection remains
active. Chat uses authenticated WebSocket delivery with polling fallback; it
does not support message attachments. Patients can upload private PDF, JPEG, and PNG attachments to
their records, and patients plus connected doctors can list and open them with
short-lived links. Uploads also require a reachable private ClamAV scanner; the
backend rejects uploads unless it confirms a clean scan. Configure the private
bucket and an approved retention schedule before real documents are used.
Connected doctors can record medication instructions for a patient, and patients
can review prescriptions from current and past care connections. The app does not
send prescriptions to pharmacies or provide medication guidance.
Confirmed appointments include a video-call action for the patient and doctor.
Calls use the ZEGOCLOUD Flutter SDK with appointment-scoped room IDs issued by
the backend. The backend does not need ZEGOCLOUD credentials because it does
not generate provider tokens; provide the app credentials to the mobile build
at build time and never commit them.
Android 7 (API 24) or later is required for video calls.
Access tokens are kept in memory for the current session; sign in again after
closing the app. Push notifications cover connection, appointment, chat, and
prescription events. Foreground alerts appear in-app; tapping a notification
opens the related dashboard section. Push payloads do not include message or
medication details; their data field carries only an event code.

In debug builds, the app defaults to the local API address for the target
platform (Android emulator: `10.0.2.2`, iOS simulator: `127.0.0.1`). Start the
API first, then start the Android emulator app with:

```sh
flutter pub get
flutter run \
  --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1 \
  --dart-define=ZEGO_APP_ID=YOUR_ZEGO_APP_ID \
  --dart-define=ZEGO_APP_SIGN=YOUR_ZEGO_APP_SIGN
```

The Android `--dart-define` can be omitted when using the emulator because that
is the debug default. For a physical Android device, connect it to the same
Wi-Fi network as the development computer and pass the computer's LAN address
with `--dart-define=API_BASE_URL=http://<computer-lan-ip>:8000/api/v1`.
Use HTTPS for deployed environments; release builds default to the staging API
unless `API_BASE_URL` is supplied at build time.

## Android release signing and two-phone staging test

The Android Gradle release build reads signing material from the build
environment: `ANDROID_KEYSTORE_PATH`, `ANDROID_KEYSTORE_PASSWORD`,
`ANDROID_KEY_ALIAS`, and `ANDROID_KEY_PASSWORD`. If any are absent, Gradle
produces an **unsigned** APK; it never falls back to the developer debug key.
An unsigned APK is not installable as a signed release and must not be treated
as a production candidate. Keep the keystore and values in an access-controlled
CI secret store. Do not place them in this repository, `.env` files, build
logs, or chat. Use a unique, owner-approved Android application ID before
publishing; the current `com.example.medconnect_mobile` ID is for development.

The ZEGOCLOUD App Sign previously exposed in project chat must be rotated in
the ZEGOCLOUD Console before any video test. Supply the rotated value to CI as
`ZEGO_APP_SIGN` and the project App ID as `ZEGO_APP_ID`; pass them to Flutter
as build defines only inside the secured build job. Do not paste actual values
into a terminal command saved in shell history or into documentation. Without
those values, video calling stays unconfigured in the app build.

Use only synthetic accounts and data for staging verification.

Use the staging API for phones on different networks:

```sh
flutter pub get
flutter build apk --release \
  --dart-define=API_BASE_URL=https://medconnect-x-staging-api.onrender.com/api/v1 \
  --dart-define=ZEGO_APP_ID=YOUR_ZEGO_APP_ID \
  --dart-define=ZEGO_APP_SIGN=YOUR_ZEGO_APP_SIGN
```

The command above is an example only: replace placeholders through your secure
CI configuration, not in tracked files or shared chat. Install
`build/app/outputs/flutter-apk/app-release.apk` on both Android phones only
after confirming the artifact is signed with the intended release key.

Before joining a call, prepare:

1. A patient account and a doctor account.
2. An accepted patient-doctor connection.
3. A confirmed appointment for the current time.
4. Both phones connected to the internet.
5. Camera and microphone permissions allowed on both phones.

The video-call button is available during the appointment join window: from
15 minutes before the appointment until 30 minutes after it ends. Join from
both appointment screens, then verify camera, microphone, audio output, mute,
camera toggle, and hang-up behavior.

If the app reports that video calling is not configured, the APK was built
without valid `ZEGO_APP_ID` and `ZEGO_APP_SIGN` values. If the API cannot be
reached, verify that the phone has internet access and that the build uses the
staging API URL above. If the appointment cannot join, check its status,
connection status, participant account, and join window.

## Structure

- `lib/core/`: shared foundations and cross-cutting concerns
- `lib/config/`: environment and application configuration
- `lib/models/`: client-side data models
- `lib/services/`: integrations such as auth, notifications, and realtime
- `lib/repositories/`: data access abstractions
- `lib/features/`: feature-oriented screens and workflows
- `lib/widgets/`: reusable presentation components
- `test/`: mobile unit, widget, and integration tests

The app entry point in `lib/main.dart` now contains startup wiring and part
declarations only. Authentication, patient, doctor, records, prescriptions, and
chat screens live under `lib/features/`; shared presentation and record cards
live under `lib/widgets/`. These files currently use one Dart library to keep
existing private helpers compatible during the extraction. Typed domain models,
repositories, and independent feature libraries remain follow-up work. The API
client lives in `lib/services/medconnect_api.dart`.
