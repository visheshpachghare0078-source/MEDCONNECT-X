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
- `GET` and `POST /api/v1/profile` read or update the signed-in user's profile.
- `POST /api/v1/doctor-verifications` lets a doctor submit their specialty and license details for review. `GET /api/v1/doctor-verifications/me` shows their latest request.
- `GET /api/v1/admin/doctor-verifications` lists requests for review; `PATCH /api/v1/admin/doctor-verifications/{request_id}` approves or rejects one.
- `GET /api/v1/doctors` lists verified doctors, with optional `query`, `specialty`, and `limit` filters.
- `POST /api/v1/connections/requests` lets a patient request a connection with a verified doctor. Doctors can list requests with `GET /api/v1/connections/requests/incoming` and accept or reject them with `PATCH /api/v1/connections/requests/{request_id}`.
- `GET /api/v1/connections` lists accepted connections for the signed-in patient or doctor. Either participant can revoke a pending or accepted connection with `DELETE /api/v1/connections/{connection_id}`.

The API uses the configured `DATABASE_URL`; without one, it uses an in-memory SQLite database for local development. Docker Compose configures local PostgreSQL. Tables are currently created from SQLAlchemy metadata, so production database migrations still need to be added.

Doctor verification routes expose license details only to the submitting doctor and users with the `admin` role. Public registration accepts only `patient` or `doctor`; provision administrator accounts through a trusted operator-controlled process before enabling verification review.

Create an administrator from a trusted shell in the backend environment with `python -m app.cli create-admin --email admin@example.com --name "Admin Name"`. The command prompts for the password and does not accept it as a command-line argument.

In development, the API generates an ephemeral JWT key when `JWT_SECRET` is empty. Configure a strong `JWT_SECRET` in every non-development environment.
