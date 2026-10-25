from app.services.notification_service import NotificationService


def test_notification_delivery_failure_does_not_escape_committed_workflows(monkeypatch) -> None:
    recorded: list[tuple[str, str, str]] = []

    def fail_dispatch(*args, **kwargs) -> None:
        raise RuntimeError("private backend detail")

    monkeypatch.setattr(NotificationService, "_dispatch_to_user", fail_dispatch)
    monkeypatch.setattr(
        NotificationService,
        "_record_delivery",
        lambda user_id, event, status: recorded.append((user_id, event, status)),
    )

    NotificationService.send_to_user(
        "user-id", title="Update", body="An update is available.", event="appointment_updated"
    )

    assert recorded == [("user-id", "appointment_updated", "failed")]
