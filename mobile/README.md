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

Run the API first, then start the Android emulator app with:

```sh
flutter pub get
flutter run \
  --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1 \
  --dart-define=ZEGO_APP_ID=YOUR_ZEGO_APP_ID \
  --dart-define=ZEGO_APP_SIGN=YOUR_ZEGO_APP_SIGN
```

For the iOS simulator use `http://127.0.0.1:8000/api/v1`. For a physical device, use
the development computer's LAN address. Use HTTPS for deployed environments.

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
