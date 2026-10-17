"""Optional Firebase Admin SDK initialization for backend integrations."""

from pathlib import Path

import firebase_admin
from firebase_admin import credentials

from app.core.config import settings


def initialize_firebase_admin() -> None:
    """Initialize Firebase Admin when a service-account file is configured."""
    credential_path = settings.firebase_credentials_path
    if not credential_path:
        return

    key_file = Path(credential_path)
    if not key_file.is_file():
        raise RuntimeError("Configured Firebase service-account file was not found.")

    try:
        firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app(credentials.Certificate(str(key_file)))
