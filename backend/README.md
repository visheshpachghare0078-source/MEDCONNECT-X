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
- Administrator sign-in also requires a six-digit TOTP authenticator code. The TOTP secret is encrypted in the database, each code can be used only once, and provisioning or replacement is restricted to the trusted operator CLI.
- `POST /api/v1/logout` revokes the signed-in access token on the server and records a privacy-minimized audit event. It requires the current bearer token and returns no content.
- `POST /api/v1/password-reset/request` returns the same `202` response for known and unknown addresses and queues a one-time code by email. `POST /api/v1/password-reset/confirm` consumes a single-use code (30-minute lifetime by default), changes the password, and invalidates all existing access tokens for that user. Both routes are IP-rate-limited; reset delivery requires SMTP configuration.
- Shared fixed-window limits apply to login (20 per IP/15 minutes), registration (10 per IP/hour), password-reset requests (5 per IP/hour), reset confirmations (10 per IP/15 minutes), doctor-directory queries (90 per user/minute), chat sends (30 per user/minute), device registration (10 per user/hour), video-session requests (10 per user/hour), and administrator audit-feed reads (60 per user/5 minutes) by default. Exceeded limits return `429` with `Retry-After`; the database stores HMAC hashes instead of raw client IP addresses and periodically removes buckets older than 24 hours. Each threshold and window is configurable through its matching `*_RATE_LIMIT` and `*_RATE_WINDOW_SECONDS` variables in `backend/.env.example`.
- Medical-document uploads are limited to 10 per patient per hour by default, and signed-link creation is limited to 60 per user per hour. Uploads accept only PDF, JPEG, or PNG files up to 20 MiB and require a clean ClamAV scan before storage. Configure `MEDICAL_DOCUMENT_SCANNER_HOST`, port, and timeout with the scanner on a private network, plus matching `MEDICAL_DOCUMENT_*_RATE_*` settings and the Nginx request-size limit. Missing scanner availability fails closed.
- Expanded care workflows include doctor availability, appointment feedback, doctor-authored visit summaries, and queued appointment reminders. See `docs/features/expanded-care-workflows.md` for migration and Render Cron setup; reminders are not sent until the worker is scheduled with database and Firebase credentials.
- `GET` and `POST /api/v1/profile` read or update the signed-in user's profile.
- `POST /api/v1/doctor-verifications` lets a doctor submit their specialty and license details for review. `GET /api/v1/doctor-verifications/me` shows their latest request.
- `GET /api/v1/admin/doctor-verifications` lists requests for review; `PATCH /api/v1/admin/doctor-verifications/{request_id}` approves or rejects one.
- `GET /api/v1/doctors` lists verified doctors, with optional `query`, `specialty`, and `limit` filters.
- `POST /api/v1/connections/requests` lets a patient request a connection with a verified doctor. Patients can check request status with `GET /api/v1/connections/requests/outgoing`; doctors can list pending requests with `GET /api/v1/connections/requests/incoming` and accept or reject them with `PATCH /api/v1/connections/requests/{request_id}`.
- `GET /api/v1/connections` lists accepted connections for the signed-in patient or doctor. Either participant can revoke a pending or accepted connection with `DELETE /api/v1/connections/{connection_id}`.
- Patients can request a future appointment on an accepted connection with `POST /api/v1/appointments`. Both participants can list appointments with `GET /api/v1/appointments`; doctors confirm or decline pending requests with `PATCH /api/v1/appointments/{appointment_id}`, and either participant can cancel a pending or confirmed visit with `DELETE /api/v1/appointments/{appointment_id}`.
- Either participant can request an appointment-scoped ZEGOCLOUD room with `POST /api/v1/appointments/{appointment_id}/video-session`. The route checks the caller, active connection, appointment status, and 15-minute-before / 30-minute-after join window. The backend returns only the room identifier; provide the ZEGOCLOUD credentials to the mobile build through secret-safe CI variables.
- Patients and doctors can register or remove their FCM device token with `PUT` and `DELETE /api/v1/notifications/device-token`. Generic alerts are sent for connection, appointment, chat, and prescription events; FCM data carries event codes, while visible alert text omits message and medication details.
- A connected doctor can optionally transcribe a selected chat voice message with `POST /api/v1/connections/{connection_id}/audio-messages/{message_id}/transcript`. This requires explicit user consent in the mobile UI and the backend settings `AUDIO_TRANSCRIPTION_ENABLED=true` plus a server-side `AUDIO_TRANSCRIPTION_API_KEY`. Audio is sent to the configured OpenAI-compatible transcription endpoint; keep this disabled unless the provider, data handling, and account terms are approved for the environment. The resulting transcript is returned for doctor review and is not stored by this endpoint. Audio consultation SOAP drafting uses the configured LLM only when enabled; otherwise it labels and returns a local rules-based draft. Every draft requires clinician review.
- Connected patients and doctors can read and send text messages with `GET` and `POST /api/v1/connections/{connection_id}/messages`. Access is limited to participants while the connection is accepted; message lists return at most 100 items per request. To load an older page, pass both `before_created_at` and `before_message_id` from the oldest message currently displayed. The timestamp and ID form a stable cursor, including when messages share a timestamp; supplying only one cursor field returns `422`. An authenticated WebSocket at `/api/v1/connections/{connection_id}/messages/realtime` pushes new messages to accepted participants. This pilot fan-out is process-local; use a shared broker and integrate a client subscriber before enabling multiple API workers.
- Patients can create and list text health records with `POST` and `GET /api/v1/medical-records`. Patient and connected-doctor record lists are bounded to 50 by default (maximum 100); fetch older pages using `before_recorded_on`, `before_created_at`, and `before_record_id` from the last displayed item. The cursor parameters must be supplied together. Doctors can read records only while their care connection is accepted. Patients can attach PDF, JPEG, and PNG documents through `POST /api/v1/medical-records/{medical_record_id}/documents`; the owner or a doctor with an accepted connection can list metadata and request a 60-second download link. Configure the private bucket, server-only service-role key, and retention schedule using [`docs/security/medical-document-storage.md`](../docs/security/medical-document-storage.md).
- Doctors can create and list medication instructions with `POST` and `GET /api/v1/connections/{connection_id}/prescriptions` while connected to the patient. Patients can read their own prescription history with `GET /api/v1/prescriptions`, including prescriptions from past connections.
- Sign-out and medical-record, medical-document upload/read/link, prescription, doctor-verification, chat, care-connection, appointment, and video-session actions create privacy-minimized audit events. Administrators can inspect recent entries with `GET /api/v1/admin/audit-events`, filter by actor, action, resource type, and timezone-aware time range, and page back with the last event's timestamp and ID; event rows omit clinical text, appointment times, file paths, and credentials.

The API uses the configured `DATABASE_URL`; without one, it uses an in-memory SQLite database for local development. In development, missing tables are created from SQLAlchemy metadata, but existing tables are not changed automatically. Apply Alembic migrations to any existing local or deployed database before starting the API after a schema change. Docker Compose configures local PostgreSQL.

Each API request receives an `X-Request-ID` response header. Structured request logs include that ID, the matched route template, HTTP method, response status, duration, and exception type. They omit request/response bodies, query values, authorization headers, and client addresses. The Docker command disables Uvicorn access logs, which can include full request URLs. Preserve this setting in deployed server commands, keep application logs in access-controlled storage, and set retention through the hosting platform.

The checked server contract is `openapi.json`. After changing a route or schema,
regenerate it from this directory with `python scripts/export_openapi.py` and
review the snapshot diff. CI runs the same exporter in check mode and rejects
stale snapshots. Flutter and administrator client bindings are still maintained
manually; generating and checking those client contracts remains follow-up work.

The starter k6 profile and safe-target instructions are in
[`docs/operations/performance-baseline.md`](../docs/operations/performance-baseline.md).
It has not been run, so its thresholds are investigation targets rather than
measured service capacity.

From the `backend/` directory, apply schema migrations with `alembic upgrade head`. For a database that already has tables created by an earlier development version, back it up and verify its schema against the initial migration before recording that baseline with `alembic stamp 0001_initial_schema`, then run `alembic upgrade head` to apply later revisions, including `0008_medical_record_documents`. Stamping records migration history without changing tables. Do not stamp a database whose schema has drifted; reconcile it with a reviewed migration first.

Video calls use the ZEGOCLOUD Flutter client SDK. The backend checks appointment participation and the join window before returning an appointment-scoped room. Provide `ZEGO_APP_ID` and `ZEGO_APP_SIGN` to Flutter through CI build defines; they are not required by the backend because it does not generate provider tokens. The Android app requires camera and microphone permission and Android 7 (API 24) or later.

The Flutter chat screen uses an authenticated WebSocket for new messages,
reconnects automatically, and falls back to polling while disconnected. The
backend fan-out is process-local; use a shared broker before running multiple
API workers. Chat messages, record notes, and prescription instructions are
stored as plain text in the configured database. Prescription records do not
connect to pharmacies, provide prescribing guidance, or send refills. This
prototype is for local development with test data, not real patient information
or urgent medical advice.

Audio voice notes are stored inline in the chat-message database row (base64
encoded) and limited to 2 MiB. The mobile recorder automatically sends at three
minutes at its configured bitrate to retain file-size margin. Optional speech
transcription is disabled by default; after a doctor confirms in the app, the
selected patient recording is sent to the configured transcription provider.

The React admin app can call the API from the local Vite origins listed in `CORS_ORIGINS`. Set that comma-separated setting to the deployed admin origins when hosting the dashboard elsewhere.

### Verification and connection flow

1. A doctor registers with `{"role":"doctor"}` and submits `specialty`, `license_number`, and `issuing_region` to `/api/v1/doctor-verifications`.
2. An administrator reviews pending items from `/api/v1/admin/doctor-verifications` and sends `{"decision":"approved"}` or `{"decision":"rejected","note":"..."}` to the review endpoint.
3. A patient finds an approved doctor in `/api/v1/doctors` and sends that doctor's `doctor_id` to `/api/v1/connections/requests`.
4. The doctor accepts or rejects the request. Patients can check sent-request status, and either participant can revoke an active connection.
5. A connected patient proposes an appointment using ISO 8601 timestamps with timezone offsets. The doctor confirms or declines; overlapping confirmed appointments for the same doctor are rejected. Revoking a care connection cancels its pending and confirmed appointments.

All authenticated endpoints use the access token returned by register or login in the `Authorization: Bearer <token>` header. Signing out revokes that token server-side; clients clear local state immediately. If the API cannot be reached during sign-out, the local session is still cleared and the token expires after its 60-minute lifetime. Admin review requires a separately provisioned admin account.

Doctor verification routes expose license details only to the submitting doctor and users with the `admin` role. Public registration accepts only `patient` or `doctor`; provision administrator accounts through a trusted operator-controlled process before enabling verification review.

Configure `MFA_ENCRYPTION_KEY` with a Fernet key before provisioning administrators. Generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` in the backend environment, and store it in the deployment secret manager. Create an administrator from a trusted shell with `python -m app.cli create-admin --email admin@example.com --name "Admin Name"`. The command prompts for the password, creates MFA, and prints a one-time enrollment secret/URI; deliver it to the administrator over a secure channel. Existing administrators can be enrolled or recovered with `python -m app.cli rotate-admin-mfa --email admin@example.com`. This replaces the previous secret, so the operator must securely deliver the newly printed one-time enrollment value.

In development, the API generates an ephemeral JWT key when `JWT_SECRET` is empty. Set `ENVIRONMENT` explicitly in each deployment; outside development, configure the same strong `JWT_SECRET` and `MFA_ENCRYPTION_KEY` across every API instance. The JWT key signs access tokens and protects rate-limit identity hashes and reset-token digests; the Fernet key encrypts administrator TOTP secrets. Configure `TRUSTED_PROXY_IPS` with the ingress proxy's IP addresses or CIDR ranges before enabling forwarded client-IP handling. The Docker image disables Uvicorn's automatic proxy-header rewriting so the API applies this trusted-proxy allowlist itself. Forwarded headers are ignored for untrusted peers. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM_EMAIL`, and optionally the matching SMTP username/password to enable account recovery. The default connection uses STARTTLS on port 587. For implicit SSL, set `SMTP_STARTTLS=false` and `SMTP_USE_SSL=true`; SMTP credentials require encrypted transport, and every non-development SMTP connection must use TLS. Apply migrations through `0008_medical_record_documents` before deploying session revocation, rate limits, password recovery, or administrator MFA. Older access tokens without a token ID are rejected and require users to sign in again; tokens with an ID but no token-version claim remain compatible as version zero. Rotating `MFA_ENCRYPTION_KEY` requires each administrator to be re-provisioned with the trusted CLI before they can sign in again.

## Push notification credentials

The Android app uses the Firebase project configured in `mobile/android/app/google-services.json`. For backend delivery, configure either `FIREBASE_CREDENTIALS_PATH` to a Firebase Admin service-account JSON file, or all three `FIREBASE_PROJECT_ID`, `FIREBASE_CLIENT_EMAIL`, and `FIREBASE_PRIVATE_KEY` values. Keep these credentials in the deployment secret manager. On Render, upload the JSON as a Secret File and set `FIREBASE_CREDENTIALS_PATH=/etc/secrets/firebase-service-account.json`; redeploy after saving. The app registers its FCM token after sign-in and removes it on sign-out. Android 13 and later require the user to allow notifications when prompted.

These application limits protect the listed endpoints from ordinary repeated requests. Configure volumetric denial-of-service protection and request-size limits at the hosting ingress as well; an API-level counter cannot absorb traffic that saturates the network or database before the request reaches the application.

When an identity first exceeds a configured limit, the API emits a structured
`security.rate_limit.threshold_exceeded` warning with a per-window HMAC identity
hash and scope, without raw IP addresses or account identifiers. Forward stdout
to an access-controlled log service and configure alert rules there. The
repository's Nginx ingress example and deployment requirements are documented in
[`docs/security/abuse-monitoring.md`](../docs/security/abuse-monitoring.md).
