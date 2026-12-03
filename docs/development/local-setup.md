# Local Setup

## Backend

Keep local values in the repository-root `.env`; `.env` files and
`backend/secrets/` are ignored by Git. Set `DATABASE_URL` to the Supabase
PostgreSQL connection string. Standard `postgresql://` URLs are adapted to the
installed psycopg 3 driver automatically. If `DATABASE_URL` is unset, Compose
uses its local PostgreSQL service instead.

The Android app and backend Firebase setup use different configuration files:

- Flutter uses `mobile/android/app/google-services.json` and the generated
  options in `mobile/lib/firebase_options.dart`.
- Firebase Admin uses the private
  `backend/secrets/firebase-service-account.json`. Do not print, copy, or commit
  this file. The Firebase Compose override mounts it read-only into the API
  container.

Before starting against an existing local PostgreSQL database, apply pending
migrations with `docker compose run --build --rm api alembic upgrade head`. If
that database predates Alembic, follow the baseline and backup procedure in the
backend README first; do not stamp a database until its schema has been checked.
The API does not run schema migrations automatically at startup.
Set `MFA_ENCRYPTION_KEY` in the repository-root `.env` before creating an
administrator. Existing administrator accounts need `rotate-admin-mfa` once
after migration so sign-in can require an enrolled authenticator.

From the repository root, start the API with the Firebase Admin mount:

```sh
docker compose -f docker-compose.yml -f docker-compose.firebase.yml up --build api
```

This starts the API after PostgreSQL reports healthy. The `/api/v1/health`
endpoint is a liveness check. The `/api/v1/ready` endpoint probes the database
and returns HTTP 503 when a production database is unconfigured or unreachable;
Docker Compose uses it as the API health check. In development, the in-memory
SQLite fallback remains ready when no `DATABASE_URL` is set. The API keeps its
own registration and login endpoints and issues JWT access tokens. If medical
document storage is configured, readiness also requires a reachable ClamAV
scanner.

To exercise medical-document uploads locally, start the private ClamAV profile
with the API. Its first startup downloads signature data and may take several
minutes; upload requests fail closed until the daemon can return a clean scan:

```sh
docker compose --profile security -f docker-compose.yml -f docker-compose.firebase.yml up --build api clamav
```

ClamAV's port is not published to the host. Keep API and scanner on a trusted
private network, and review memory capacity and signature freshness for the
environment where they run.

## Android emulator

The API must be reachable on the Mac at port `8000`. The emulator reaches the
host through `10.0.2.2`, and the app's default API URL already uses that address.
From `mobile/`, start the app with:

```sh
flutter pub get
flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
```

If a Flutter/Gradle build is already running, wait for that invocation rather
than starting another.

### Physical Android device (LAN debug build)

Debug builds default to `10.0.2.2` for the Android emulator. On a physical
Android phone on the same Wi-Fi network as your Mac, pass the Mac's LAN IP via
`--dart-define=API_BASE_URL`:

1. Find your Mac's Wi-Fi LAN IP:
   ```sh
   ipconfig getifaddr en0
   ```
2. Start the backend bound to all interfaces (`0.0.0.0:8000`) so the phone can reach it:
   ```sh
   cd backend && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
3. Run the mobile app pointing to that LAN address:
   ```sh
   cd mobile
   flutter run --dart-define=API_BASE_URL=http://<MAC_LAN_IP>:8000/api/v1
   ```

Release/deployed builds automatically default to the HTTPS staging API. Use HTTPS for all deployed environments.

## Firebase Messaging

Firebase Core is initialized at app startup. On sign-in, the app requests
notification permission and registers its FCM token with the authenticated API;
the backend associates tokens with users and sends generic alerts for connection,
appointment, chat, and prescription events. Configure backend Firebase Admin
credentials using either `FIREBASE_CREDENTIALS_PATH` for a service-account JSON
file or all three `FIREBASE_PROJECT_ID`, `FIREBASE_CLIENT_EMAIL`, and
`FIREBASE_PRIVATE_KEY` environment variables. Foreground messages show an
in-app notice. Tapping a background or launch notification opens the matching
dashboard section. The FCM data payload carries an event code; visible alert text
does not contain message or medication details.

## Profile photos

Profile photos are normalized by the API to JPEG and stored in a private
Supabase Storage bucket named `profile-photos`. Alembic revision
`0021_profile_photo_bucket` creates or configures it as private, with a 1 MB
maximum object size and `image/jpeg` as its only allowed MIME type. Revision
`0020_profile_photos` adds the nullable `profiles.photo_storage_key` column.
The API issues short-lived signed view URLs and uses the existing server-only
`SUPABASE_SERVICE_ROLE_KEY`. Apply the pending Alembic revisions before
deploying the API that uses profile photos. Never put the service-role key in
the mobile app.

The mobile app keeps a bounded, app-sandbox cache of profile photos for up to
7 days (maximum 200 images), keyed by account ID so rotating signed URLs do not
duplicate cached copies. Replacing or removing a photo evicts its cached image;
sign-out clears the profile-photo cache. Medical documents and other clinical
records are not cached by this feature.

The admin dashboard can be started separately with `npm install` and
`npm run dev` from `admin/`.
