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

From the repository root, start the API with the Firebase Admin mount:

```sh
docker compose -f docker-compose.yml -f docker-compose.firebase.yml up --build api
```

This starts the API and its declared PostgreSQL dependency. The health endpoint
at `http://localhost:8000/api/v1/health` is a liveness check; it does not prove
that the database connection is usable. The API keeps its own registration and
login endpoints and issues JWT access tokens.

## Android emulator

The API must be reachable on the Mac at port `8000`. The emulator reaches the
host through `10.0.2.2`, and the app's default API URL already uses that address.
From `mobile/`, start the app with:

```sh
flutter pub get
flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
```

If a Flutter/Gradle build is already running, wait for that invocation rather
than starting another. For a physical Android device, use the Mac's LAN address
instead. Use HTTPS for deployed environments.

## Firebase Messaging status

Firebase Core is initialized at app startup, and Firebase Admin is initialized
when its mounted credential file is configured. `firebase_messaging` is
installed, but the app does not yet request notification permission, obtain or
register an FCM token, or handle messages. The next small step is to agree on an
authenticated token-registration API contract before wiring those client
operations; no notification behavior or token storage design is assumed here.

The admin dashboard can be started separately with `npm install` and
`npm run dev` from `admin/`.