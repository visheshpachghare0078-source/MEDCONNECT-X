# Mobile

This directory contains the Flutter and Dart mobile application for doctors and patients.

The current app includes account registration/sign-in, doctor credential submission,
patient doctor discovery, patient-doctor connection requests and decisions, and
appointment scheduling, text chat, and text health records. Patients can add
and view records; connected doctors can read them while the connection remains
active. Chat refreshes messages periodically; it does not yet use WebSockets or
attachments. Health records currently support notes only, not file uploads.
Connected doctors can record medication instructions for a patient, and patients
can review prescriptions from current and past care connections. The app does not
send prescriptions to pharmacies or provide medication guidance.
Confirmed appointments include a video-call action for the patient and doctor.
Calls use private Daily rooms and short-lived join tokens issued by the backend.
Access tokens are kept in memory for the current session; sign in again after
closing the app. Push notifications cover connection, appointment, chat, and
prescription events. Foreground alerts appear in-app; tapping a notification
opens the related dashboard section. Push payloads do not include message or
medication details; their data field carries only an event code.

Run the API first, then start the Android emulator app with:

```sh
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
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

The current app entry point hosts the authentication, patient, and doctor workflows.
The API client lives in `lib/services/medconnect_api.dart`; as the app grows, the
screens can be split into the feature and shared layers above.
