# MEDCONNECT X

MEDCONNECT X is a healthcare communication and care-coordination platform for doctors and patients. The repository contains a modular-monolith FastAPI backend and Flutter app, including JWT-based account access, profiles, doctor verification, and patient-doctor connection workflows.

## Technology Stack

- Flutter and Dart for mobile applications
- Python and FastAPI for the backend modular monolith
- PostgreSQL through Supabase
- SQLAlchemy and Pydantic
- FastAPI-managed JWT authentication
- Firebase Core, Firebase Admin, device-token registration, and generic care-event alerts
- PyTorch, scikit-learn, and Hugging Face Transformers for isolated ML work
- React or Next.js for the admin dashboard
- Docker and Git/GitHub

## High-Level Architecture

The repository is one project and one Git repository. The FastAPI backend is organized by responsibility and will remain a modular monolith initially. Flutter code is feature-oriented. ML experiments, datasets, and evaluation plans live under `ml/`; runtime inference components are packaged behind backend service boundaries. Supabase provides hosted PostgreSQL and platform services; no separate microservices are introduced at this stage.

## Folder Structure

```text
mobile/    Flutter application structure and mobile tests
backend/   FastAPI modular monolith structure and backend tests
ml/        Datasets, notebooks, training, inference, and evaluation
admin/     Admin dashboard structure
docs/      Architecture, API, database, security, ML, and development notes
tests/     Cross-module integration and end-to-end test areas
.github/   GitHub Actions workflow area
```

## Development Phases

1. Architecture
2. Database design
3. Backend foundation
4. Flutter foundation
5. Authentication
6. Doctor/patient profiles
7. Doctor-patient connections
8. Appointments
9. Chat and realtime communication
10. Medical records
11. Prescriptions and medications
12. Notifications
13. AI/ML features
14. Admin dashboard
15. Security and audit logging
16. Testing
17. Deployment

For the prioritized delivery stages and production-readiness gate, see the
[product roadmap](docs/roadmap.md).
The [project progress scorecard](docs/project-progress.md) tracks the agreed
95% secure startup pilot target and distinguishes repository delivery from
hosted deployment evidence.

## Working as a Two-Developer Team

Both developers work across the whole product rather than permanently dividing into frontend and backend roles. For each phase, agree on the contract first, make small vertical changes, review one another's work, and keep module boundaries explicit. Use feature branches and pull requests in this single repository. Pair on cross-cutting concerns such as authentication, data contracts, security, and integration tests.

## Security Rules

- Never commit passwords, API keys, Supabase service-role keys, Firebase secrets, or real patient data.
- Keep local secrets in ignored `.env` files; use the checked-in `.env.example` files only for variable names.
- Use least-privilege credentials and server-side access for protected operations.
- Treat medical data as sensitive and include auditability in feature design.
- Do not place production credentials in Docker Compose, documentation, tests, or notebooks.
- Review the [security threat model](docs/security/threat-model.md) and close its pilot gates before using real patient data.
- Configure [abuse monitoring and ingress controls](docs/security/abuse-monitoring.md) in the actual hosting environment; repository examples do not prove deployed protections.
- Review the [medical-document storage workflow](docs/security/medical-document-storage.md) before configuring its private bucket or using real files.
- Use the [data lifecycle decision draft](docs/security/data-lifecycle.md) to settle retention, export, correction, deletion, and incident workflows before the pilot.

## Local Setup

See [docs/development/local-setup.md](docs/development/local-setup.md) for the
current backend, Supabase, Firebase, and Android emulator setup instructions.
Keep local credentials in ignored `.env` files and keep the Firebase Admin
service-account file under the ignored `backend/secrets/` directory.

The API liveness check is available at
`http://localhost:8000/api/v1/health`; `/api/v1/ready` checks the database
connection for deployment readiness. The mobile app uses the backend's
registration/login JWT flow; sign-out asks the backend to revoke the current access
token and clears the local session immediately. Firebase Authentication and Supabase Auth are not
used for app sign-in. Firebase push registration covers connection, appointment,
chat, and prescription events. Foreground notices appear in-app; tapping a push
opens the relevant dashboard section. Notification payloads omit message and
medication details. The chat MVP supports text messages over accepted
patient-doctor connections, authenticated WebSocket delivery, and polling
fallback. The
medical-records MVP stores patient-created text summaries, visible to their
currently connected doctors. Patients can attach private PDF, JPEG, and PNG
files from the mobile app; connected doctors can request short-lived download
links. The pilot bucket, retention policy, and scheduled cleanup still need
deployment configuration. Doctors can also
record medication instructions for accepted care connections, and patients can
review their prescription history. This is a record-keeping workflow, not an
electronic prescribing or pharmacy integration. Use test data only.

The first AI/ML feature is an experimental TF-IDF ranker for explicit doctor-name
searches in the verified directory. It ranks names only, leaves the choice to the
user, and does not interpret symptoms or provide clinical recommendations. No
clinical prediction model is approved or integrated. Before starting another
experiment, review the [AI/ML governance guide](docs/ai-ml/model-governance.md)
and [dataset split instructions](ml/preprocessing/README.md).

## Testing

From the repository root, run the backend suite with
`backend/.venv/bin/python -m pytest -q backend/tests`. Run administrator tests
and build with `npm --prefix admin test` and `npm --prefix admin run build`.
From `mobile/`, run `flutter analyze` and `flutter test`. GitHub Actions checks
the backend, OpenAPI snapshot, SQLite migrations, admin tests/build, Flutter
analysis/widget tests, and synthetic ML evaluation/drift. Cross-workflow API
tests live under `backend/tests/`.
