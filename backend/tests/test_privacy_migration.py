from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.config import settings


def test_privacy_fulfillment_migration_on_sqlite(tmp_path, monkeypatch) -> None:
    """Verify that 0012_privacy_fulfillment applies and reverses cleanly on SQLite."""
    database_url = f"sqlite:///{tmp_path / 'privacy-migration.sqlite'}"
    monkeypatch.setattr(settings, "database_url", database_url)
    backend_root = Path(__file__).parents[1]
    config = Config(str(backend_root / "alembic.ini"))

    command.upgrade(config, "head")
    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert inspector.has_table("privacy_requests")

        # 0011 indexes are still present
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

        # 0012 columns are present
        privacy_columns = {c["name"] for c in inspector.get_columns("privacy_requests")}
        assert {"export_completed_at", "admin_notes"}.issubset(privacy_columns)
        user_columns = {c["name"] for c in inspector.get_columns("users")}
        assert {"deleted_at", "anonymized_at"}.issubset(user_columns)

        # downgrade removes 0012 columns
        command.downgrade(config, "0011_reviewer_foreign_key_indexes")
        inspector2 = inspect(engine)
        privacy_cols_after = {c["name"] for c in inspector2.get_columns("privacy_requests")}
        assert "export_completed_at" not in privacy_cols_after
        assert "admin_notes" not in privacy_cols_after
        user_cols_after = {c["name"] for c in inspector2.get_columns("users")}
        assert "deleted_at" not in user_cols_after
        assert "anonymized_at" not in user_cols_after

        # upgrade again
        command.upgrade(config, "head")
        inspector3 = inspect(engine)
        assert {"export_completed_at", "admin_notes"}.issubset(
            {c["name"] for c in inspector3.get_columns("privacy_requests")}
        )
    finally:
        engine.dispose()

