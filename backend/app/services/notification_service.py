"""Device-token registration and Firebase Cloud Messaging delivery."""

from __future__ import annotations

import logging
from uuid import uuid4

import firebase_admin
from firebase_admin import messaging
from sqlalchemy import select

from app.db.session import SessionLocal, init_db
from app.models.device_token import DeviceToken
from app.models.notification_delivery import NotificationDelivery
from app.models.user import User
from app.models.user_preference import UserPreference

logger = logging.getLogger(__name__)


class NotificationService:
    @classmethod
    def register_device(cls, user: User, token: str) -> None:
        init_db()
        with SessionLocal() as session:
            device = session.get(DeviceToken, token)
            if device is None:
                device = DeviceToken(token=token, user_id=user.id)
                session.add(device)
            else:
                # A device can be signed into a different account later.
                device.user_id = user.id
            session.commit()

    @classmethod
    def remove_device(cls, user: User, token: str) -> None:
        init_db()
        with SessionLocal() as session:
            device = session.get(DeviceToken, token)
            if device is not None and device.user_id == user.id:
                session.delete(device)
                session.commit()

    @classmethod
    def send_to_user(
        cls,
        user_id: str,
        *,
        title: str,
        body: str,
        event: str | None = None,
    ) -> None:
        """Send a generic notification without including care details."""
        event_key = event or "general"
        try:
            cls._dispatch_to_user(
                user_id, title=title, body=body, event=event, event_key=event_key
            )
        except Exception:
            # A committed care action must not look like it failed just because
            # push delivery or its bookkeeping is unavailable.
            logger.warning("Firebase notification dispatch failed.")
            cls._record_delivery(user_id, event_key, "failed")

    @classmethod
    def _dispatch_to_user(
        cls,
        user_id: str,
        *,
        title: str,
        body: str,
        event: str | None,
        event_key: str,
    ) -> None:
        with SessionLocal() as session:
            preferences = session.get(UserPreference, user_id)
            enabled = preferences is None or preferences.push_notifications_enabled
            if preferences is not None and event == "appointment_reminder":
                enabled = enabled and preferences.appointment_reminders_enabled
            if preferences is not None and event == "chat_message":
                enabled = enabled and preferences.message_notifications_enabled
        if not enabled:
            cls._record_delivery(user_id, event_key, "disabled")
            return
        try:
            firebase_admin.get_app()
        except ValueError:
            # Firebase is optional in local environments without credentials.
            cls._record_delivery(user_id, event_key, "unavailable")
            return

        init_db()
        with SessionLocal() as session:
            tokens = session.scalars(
                select(DeviceToken.token).where(DeviceToken.user_id == user_id)
            ).all()

        if not tokens:
            cls._record_delivery(user_id, event_key, "no_device")
            return

        delivered = False
        for token in tokens:
            try:
                messaging.send(
                    messaging.Message(
                        token=token,
                        notification=messaging.Notification(title=title, body=body),
                        data={"event": event} if event else None,
                    )
                )
                delivered = True
            except Exception:
                # Delivery failures must not undo a committed connection change.
                logger.warning("Firebase notification delivery failed.")
        cls._record_delivery(user_id, event_key, "sent" if delivered else "failed")

    @staticmethod
    def _record_delivery(user_id: str, event: str, result: str) -> None:
        try:
            with SessionLocal() as session:
                session.add(NotificationDelivery(
                    id=str(uuid4()), user_id=user_id, event=event, status=result
                ))
                session.commit()
        except Exception:
            logger.warning("Notification delivery outcome could not be recorded.")
