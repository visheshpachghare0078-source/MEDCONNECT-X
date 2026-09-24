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