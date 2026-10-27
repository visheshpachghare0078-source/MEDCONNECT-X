from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.core.config import settings


def test_reschedule_migration_accepts_preexisting_column(tmp_path, monkeypatch) -> None:
    """A manual requester column at revision 0016 is reconciled without loss."""
    database_url = f"sqlite:///{tmp_path / 'reschedule-migration.sqlite'}"
    monkeypatch.setattr(settings, "database_url", database_url)
    backend_root = Path(__file__).parents[1]
    config = Config(str(backend_root / "alembic.ini"))

    command.upgrade(config, "0016_appointment_reminders")
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE appointments ADD COLUMN "
                    "reschedule_requested_by_user_id VARCHAR(64)"
                )
            )

        command.upgrade(config, "head")

        inspector = inspect(engine)
        columns = {column["name"] for column in inspector.get_columns("appointments")}
        assert "reschedule_requested_by_user_id" in columns
        foreign_keys = inspector.get_foreign_keys("appointments")
        requester_foreign_keys = [
            foreign_key
            for foreign_key in foreign_keys
            if foreign_key.get("name") == "fk_appointments_reschedule_requester"
        ]
        assert len(requester_foreign_keys) == 1
        assert requester_foreign_keys[0]["constrained_columns"] == [
            "reschedule_requested_by_user_id"
        ]
        assert requester_foreign_keys[0]["referred_table"] == "users"
        assert requester_foreign_keys[0]["options"]["ondelete"] == "SET NULL"
    finally:
        engine.dispose()
