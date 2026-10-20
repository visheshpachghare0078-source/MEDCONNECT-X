"""Transactional email delivery for password recovery."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings


class EmailService:
    @classmethod
    def send_password_reset_code(cls, recipient: str, token: str) -> None:
        """Send a short-lived reset code through configured SMTP delivery."""
        if not settings.password_recovery_email_configured:
            raise RuntimeError("Password recovery email delivery is not configured.")

        message = EmailMessage()
        message["Subject"] = "MEDCONNECT X password reset"
        message["From"] = settings.smtp_from_email
        message["To"] = recipient
        message.set_content(
            "A password reset was requested for your MEDCONNECT X account.\n\n"
            f"Enter this one-time code in the app within {settings.password_reset_token_ttl_minutes} minutes:\n\n"
            f"{token}\n\n"
            "If you did not request this, ignore this email. Your current password remains unchanged."
        )

        if settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=10,
                context=ssl.create_default_context(),
            ) as smtp:
                cls._authenticate_and_send(smtp, message)
            return

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.ehlo()
            if settings.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            cls._authenticate_and_send(smtp, message)

    @staticmethod
    def _authenticate_and_send(smtp: smtplib.SMTP, message: EmailMessage) -> None:
        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
