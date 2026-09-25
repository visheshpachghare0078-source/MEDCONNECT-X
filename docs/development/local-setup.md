# Local Setup

1. Copy `.env.example` to `.env` and keep local secrets uncommitted.
2. Run `docker compose up --build` for the API and PostgreSQL containers.
3. Run `flutter pub get` and `flutter run` from `mobile/` for the mobile shell.
4. Run `npm install` and `npm run dev` from `admin/` for the dashboard shell.

The current milestone exposes only `GET /api/v1/health`; authentication and
domain workflows are intentionally deferred to later phases.