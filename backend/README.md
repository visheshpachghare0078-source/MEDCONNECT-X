# Backend

This directory contains the FastAPI modular monolith. It is one deployable backend with clear responsibility boundaries, not a collection of microservices.

## Structure

- `app/api/routes/`: versioned HTTP route modules
- `app/core/`: settings, security primitives, and application-wide configuration
- `app/db/`: database engine, sessions, and migrations integration
- `app/models/`: SQLAlchemy persistence models
- `app/schemas/`: Pydantic request and response contracts
- `app/services/`: use-case orchestration and integrations
- `app/repositories/`: persistence access abstractions
- `app/middleware/`: request pipeline concerns
- `app/utils/`: small shared utilities
- `tests/`: backend-focused tests

Business logic will be introduced phase by phase. Keep secrets in a local `.env` file based on `.env.example`; never commit real credentials.

## Current foundation

The backend currently includes these API workflows:

- `POST /api/v1/register` creates a patient or doctor account and returns a JWT access token. Admin accounts cannot be created through public registration.
- `POST /api/v1/login` validates credentials and returns an access token.
- `POST /api/v1/logout` revokes the signed-in access token on the server and records a privacy-minimized audit event. It requires the current bearer token and returns no content.
- Shared fixed-window limits apply to login (20 per IP/15 minutes), registration (10 per IP/hour), doctor-directory queries (90 per user/minute), chat sends (30 per user/minute), device registration (10 per user/hour), video-session requests (10 per user/hour), and administrator audit-feed reads (60 per user/5 minutes) by default. Exceeded limits return `429` with `Retry-After`; the database stores HMAC hashes instead of raw client IP addresses and periodically removes buckets older than 24 hours. Each threshold and window is configurable through its matching `*_RATE_LIMIT` and `*_RATE_WINDOW_SECONDS` variables in `backend/.env.example`.
- `GET` and `POST /api/v1/profile` read or update the signed-in user's profile.
- `POST /api/v1/doctor-verifications` lets a doctor submit their specialty and license details for review. `GET /api/v1/doctor-verifications/me` shows their latest request.
- `GET /api/v1/admin/doctor-verifications` lists requests for review; `PATCH /api/v1/admin/doctor-verifications/{request_id}` approves or rejects one.
- `GET /api/v1/doctors` lists verified doctors, with optional `query`, `specialty`, and `limit` filters.
- `POST /api/v1/connections/requests` lets a patient request a connection with a verified doctor. Patients can check request status with `GET /api/v1/connections/requests/outgoing`; doctors can list pending requests with `GET /api/v1/connections/requests/incoming` and accept or reject them with `PATCH /api/v1/connections/requests/{request_id}`.
- `GET /api/v1/connections` lists accepted connections for the signed-in patient or doctor. Either participant can revoke a pending or accepted connection with `DELETE /api/v1/connections/{connection_id}`.
- Patients can request a future appointment on an accepted connection with `POST /api/v1/appointments`. Both participants can list appointments with `GET /api/v1/appointments`; doctors confirm or decline pending requests with `PATCH /api/v1/appointments/{appointment_id}`, and either participant can cancel a pending or confirmed visit with `DELETE /api/v1/appointments/{appointment_id}`.
- Either participant can request a short-lived video session for a confirmed appointment with `POST /api/v1/appointments/{appointment_id}/video-session`. The route checks the caller, active connection, appointment status, and 15-minute-before / 30-minute-after join window. It creates a private Daily room and returns a participant-scoped, expiring token. Set `DAILY_API_KEY` in the local environment before joining calls.
- Patients and doctors can register or remove their FCM device token with `PUT` and `DELETE /api/v1/notifications/device-token`. Generic alerts are sent for connection, appointment, chat, and prescription events; FCM data carries event codes, while visible alert text omits message and medication details.
- Connected patients and doctors can read and send text messages with `GET` and `POST /api/v1/connections/{connection_id}/messages`. Access is limited to participants while the connection is accepted; message lists return at most 100 items per request.
- Patients can create and list text health records with `POST` and `GET /api/v1/medical-records`. A doctor can read a patient's records through `GET /api/v1/connections/{connection_id}/medical-records` only while that connection is accepted. This first version does not upload files or support editing records.
- Doctors can create and list medication instructions with `POST` and `GET /api/v1/connections/{connection_id}/prescriptions` while connected to the patient. Patients can read their own prescription history with `GET /api/v1/prescriptions`, including prescriptions from past connections.
- Sign-out and medical-record, prescription, doctor-verification, chat, care-connection, appointment, and video-session actions create privacy-minimized audit events. Administrators can inspect recent entries with `GET /api/v1/admin/audit-events`, filter by actor, action, resource type, and timezone-aware time range, and page back with the last event's timestamp and ID; event rows omit clinical text, appointment times, and credentials.

The API uses the configured `DATABASE_URL`; without one, it uses an in-memory SQLite database for local development. In development, tables are created from SQLAlchemy metadata. Non-development environments must apply Alembic migrations before starting the API. Docker Compose configures local PostgreSQL.

Each API request receives an `X-Request-ID` response header. Structured request logs include that ID, the matched route template, HTTP method, response status, duration, and exception type. They omit request/response bodies, query values, authorization headers, and client addresses. The Docker command disables Uvicorn access logs, which can include full request URLs. Preserve this setting in deployed server commands, keep application logs in access-controlled storage, and set retention through the hosting platform.

From the `backend/` directory, apply schema migrations with `alembic upgrade head`. For a database that already has tables created by an earlier development version, back it up and verify its schema against the initial migration before recording that baseline with `alembic stamp 0001_initial_schema`, then run `alembic upgrade head` to apply later revisions. Stamping records migration history without changing tables. Do not stamp a database whose schema has drifted; reconcile it with a reviewed migration first.

Video calls use Daily's Flutter SDK and REST API. Keep the Daily API key on the backend only; never add it to Flutter build arguments or app configuration. The video button appears for confirmed appointments, while the API enforces the allowed call time.

Chat currently uses client polling rather than WebSockets. Chat messages, record notes, and prescription instructions are stored as plain text in the configured database. Prescription records do not connect to pharmacies, provide prescribing guidance, or send refills. This prototype is for local development with test data, not real patient information or urgent medical advice.

The React admin app can call the API from the local Vite origins listed in `CORS_ORIGINS`. Set that comma-separated setting to the deployed admin origins when hosting the dashboard elsewhere.

### Verification and connection flow

1. A doctor registers with `{"role":"doctor"}` and submits `specialty`, `license_number`, and `issuing_region` to `/api/v1/doctor-verifications`.
2. An administrator reviews pending items from `/api/v1/admin/doctor-verifications` and sends `{"decision":"approved"}` or `{"decision":"rejected","note":"..."}` to the review endpoint.
3. A patient finds an approved doctor in `/api/v1/doctors` and sends that doctor's `doctor_id` to `/api/v1/connections/requests`.
4. The doctor accepts or rejects the request. Patients can check sent-request status, and either participant can revoke an active connection.
5. A connected patient proposes an appointment using ISO 8601 timestamps with timezone offsets. The doctor confirms or declines; overlapping confirmed appointments for the same doctor are rejected. Revoking a care connection cancels its pending and confirmed appointments.

All authenticated endpoints use the access token returned by register or login in the `Authorization: Bearer <token>` header. Signing out revokes that token server-side; clients clear local state immediately. If the API cannot be reached during sign-out, the local session is still cleared and the token expires after its 60-minute lifetime. Admin review requires a separately provisioned admin account.

Doctor verification routes expose license details only to the submitting doctor and users with the `admin` role. Public registration accepts only `patient` or `doctor`; provision administrator accounts through a trusted operator-controlled process before enabling verification review.

Create an administrator from a trusted shell in the backend environment with `python -m app.cli create-admin --email admin@example.com --name "Admin Name"`. The command prompts for the password and does not accept it as a command-line argument.

In development, the API generates an ephemeral JWT key when `JWT_SECRET` is empty. Configure the same strong `JWT_SECRET` across every non-development API instance; it signs access tokens and protects rate-limit identity hashes. Configure `TRUSTED_PROXY_IPS` with the ingress proxy's IP addresses or CIDR ranges before enabling forwarded client-IP handling. The Docker image disables Uvicorn's automatic proxy-header rewriting so the API applies this trusted-proxy allowlist itself. Forwarded headers are ignored for untrusted peers. Apply migrations through `0005_rate_limit_buckets` before deploying session revocation and rate limits to a non-development database. Tokens issued before server-side revocation lack the identifier it requires, so users with an active session will need to sign in again after deployment.

These application limits protect the listed endpoints from ordinary repeated requests. Configure volumetric denial-of-service protection and request-size limits at the hosting ingress as well; an API-level counter cannot absorb traffic that saturates the network or database before the request reaches the application.
