"""Private server-side storage for profile photos."""

from functools import lru_cache

from supabase import Client, create_client

from app.core.config import settings
from app.services.errors import MedicalDocumentStorageError


@lru_cache(maxsize=1)
def _client() -> Client:
    if not settings.medical_document_storage_configured:
        raise MedicalDocumentStorageError("Private profile photo storage is not configured.")
    try:
        return create_client(settings.supabase_url, settings.supabase_service_role_key)
    except Exception as exc:
        raise MedicalDocumentStorageError("Private profile photo storage is unavailable.") from exc


class ProfilePhotoStorage:
    @staticmethod
    def upload(*, storage_key: str, content: bytes) -> None:
        try:
            _client().storage.from_(settings.profile_photos_bucket).upload(
                path=storage_key,
                file=content,
                file_options={
                    "cache-control": "0",
                    "content-type": "image/jpeg",
                    "upsert": "false",
                },
            )
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Profile photo upload failed.") from exc

    @staticmethod
    def create_view_url(*, storage_key: str) -> str:
        try:
            response = (
                _client()
                .storage.from_(settings.profile_photos_bucket)
                .create_signed_url(storage_key, settings.profile_photo_signed_url_ttl_seconds)
            )
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Profile photo is temporarily unavailable.") from exc
        url = response.get("signedURL") or response.get("signedUrl")
        if not url:
            raise MedicalDocumentStorageError("Profile photo is temporarily unavailable.")
        return url

    @staticmethod
    def remove(*, storage_key: str) -> None:
        try:
            _client().storage.from_(settings.profile_photos_bucket).remove([storage_key])
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Profile photo removal failed.") from exc
