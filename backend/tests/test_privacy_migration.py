from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings


def test_reviewer_foreign_key_indexes_migrate_on_sqlite(tmp_path, monkeypatch) -> None:
    database_url = f"sqlite:///{tmp_path / 'privacy-migration.sqlite'}"
    monkeypatch.setattr(settings, "database_url", database_url)
    backend_root = Path(__file__).parents[1]
    config = Config(str(backend_root / "alembic.ini"))

    command.upgrade(config, "head")
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert inspector.has_table("privacy_requests")
        assert {
            "ix_privacy_requests_status_created",
            "ix_privacy_requests_user_created",
            "ix_privacy_requests_reviewer_user_id",
        }.issubset({index["name"] for index in inspector.get_indexes("privacy_requests")})
        assert "ix_care_connections_closed_by_user_id" in {
            index["name"] for index in inspector.get_indexes("care_connections")
        }
        assert "ix_doctor_verifications_reviewed_by_user_id" in {
            index["name"] for index in inspector.get_indexes("doctor_verifications")
        }
        assert {
            column["name"] for column in inspector.get_columns("privacy_requests")
        } == {
            "id",
            "user_id",
            "request_type",
            "status",
            "created_at",
            "updated_at",
            "resolved_at",
            "reviewer_user_id",
        }

        command.downgrade(config, "0010_privacy_requests")
        assert "ix_privacy_requests_reviewer_user_id" not in {
            index["name"] for index in inspect(engine).get_indexes("privacy_requests")
        }
        command.upgrade(config, "head")
        assert "ix_privacy_requests_reviewer_user_id" in {
            index["name"] for index in inspect(engine).get_indexes("privacy_requests")
        }
    finally:
        engine.dispose()
