from types import SimpleNamespace

from app import cli
from app.core.security import verify_password


def test_reset_admin_password_updates_hash_version_and_audit(monkeypatch, capsys) -> None:
    user = SimpleNamespace(
        id="synthetic-admin-id",
        email="admin@example.test",
        role="admin",
        deleted_at=None,
        password_hash="old-hash",
        auth_token_version=4,
    )

    class Session:
        committed = False

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def commit(self):
            self.committed = True

    session = Session()
    audit_events = []
    responses = iter(("new-synthetic-password", "new-synthetic-password"))
    monkeypatch.setattr(cli, "getpass", lambda _prompt: next(responses))
    monkeypatch.setattr(cli, "init_db", lambda: None)
    monkeypatch.setattr(cli, "SessionLocal", lambda: session)
    monkeypatch.setattr(
        cli.UserRepository,
        "get_by_email",
        lambda _repository, email: user if email == "admin@example.test" else None,
    )
    monkeypatch.setattr(
        cli.AuditService,
        "record",
        lambda _session, **event: audit_events.append(event),
    )

    cli.reset_admin_password(" Admin@Example.Test ")

    assert verify_password("new-synthetic-password", user.password_hash)
    assert user.auth_token_version == 5
    assert session.committed
    assert audit_events == [
        {
            "actor_user_id": None,
            "action": "auth.admin_password_reset",
            "resource_type": "user",
            "resource_id": "synthetic-admin-id",
        }
    ]
    assert "new-synthetic-password" not in capsys.readouterr().out


def test_reset_admin_password_rejects_non_admin_before_commit(monkeypatch) -> None:
    user = SimpleNamespace(
        id="synthetic-patient-id",
        email="patient@example.test",
        role="patient",
        deleted_at=None,
        password_hash="old-hash",
        auth_token_version=1,
    )

    class Session:
        committed = False

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def commit(self):
            self.committed = True

    session = Session()
    responses = iter(("new-synthetic-password", "new-synthetic-password"))
    monkeypatch.setattr(cli, "getpass", lambda _prompt: next(responses))
    monkeypatch.setattr(cli, "init_db", lambda: None)
    monkeypatch.setattr(cli, "SessionLocal", lambda: session)
    monkeypatch.setattr(cli.UserRepository, "get_by_email", lambda *_args: user)

    try:
        cli.reset_admin_password("patient@example.test")
    except ValueError as exc:
        assert str(exc) == "No active administrator account exists for this email."
    else:
        raise AssertionError("Expected non-admin reset to be rejected")

    assert not session.committed
    assert user.password_hash == "old-hash"
