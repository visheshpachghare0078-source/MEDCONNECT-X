"""Device-token registration and Firebase Cloud Messaging delivery."""

from __future__ import annotations

import logging

import firebase_admin
from firebase_admin import messaging
from sqlalchemy import select

from app.db.session import SessionLocal, init_db
from app.models.device_token import DeviceToken
from app.models.user import User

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
        try:
            firebase_admin.get_app()
        except ValueError:
            # Firebase is optional in local environments without credentials.
            return

        init_db()
        with SessionLocal() as session:
            tokens = session.scalars(
                select(DeviceToken.token).where(DeviceToken.user_id == user_id)
            ).all()

        for token in tokens:
            try:
                messaging.send(
                    messaging.Message(
                        token=token,
                        notification=messaging.Notification(title=title, body=body),
                        data={"event": event} if event else None,
                    )
                )
            except Exception:
                # Delivery failures must not undo a committed connection change.
                logger.warning("Firebase notification delivery failed.")
