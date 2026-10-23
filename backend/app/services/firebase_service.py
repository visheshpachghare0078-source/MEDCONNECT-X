"""Optional Firebase Admin SDK initialization for backend integrations."""

from pathlib import Path

import firebase_admin
from firebase_admin import credentials

from app.core.config import settings


def initialize_firebase_admin() -> None:
    """Initialize Firebase Admin from a service-account file or secret environment fields."""
    credential_path = settings.firebase_credentials_path
    try:
        firebase_admin.get_app()
    except ValueError:
        if credential_path:
            key_file = Path(credential_path)
            if not key_file.is_file():
                raise RuntimeError("Configured Firebase service-account file was not found.")
            credential = credentials.Certificate(str(key_file))
        else:
            fields = (
                settings.firebase_project_id,
                settings.firebase_client_email,
                settings.firebase_private_key,
            )
            if not any(fields):
                return
            if not all(fields):
                raise RuntimeError(
                    "Firebase Admin credentials are incomplete. Configure the service-account file or all required Firebase fields."
                )
            credential = credentials.Certificate(
                {
                    "type": "service_account",
                    "project_id": settings.firebase_project_id,
                    "client_email": settings.firebase_client_email,
                    "private_key": settings.firebase_private_key.replace("\\n", "\n"),
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            )
        firebase_admin.initialize_app(credential)
