from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings


def test_privacy_request_migration_round_trips_on_sqlite(tmp_path, monkeypatch) -> None:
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
        }.issubset({index["name"] for index in inspector.get_indexes("privacy_requests")})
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

        command.downgrade(config, "-1")
        assert not inspect(engine).has_table("privacy_requests")
        command.upgrade(config, "head")
        assert inspect(engine).has_table("privacy_requests")
    finally:
        engine.dispose()
