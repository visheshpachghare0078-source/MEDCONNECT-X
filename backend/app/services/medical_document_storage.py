"""Server-only access to a preconfigured private Supabase Storage bucket."""

from functools import lru_cache

from supabase import Client, create_client

from app.core.config import settings
from app.services.errors import MedicalDocumentStorageError


@lru_cache(maxsize=1)
def _client() -> Client:
    if not settings.medical_document_storage_configured:
        raise MedicalDocumentStorageError("Private document storage is not configured.")
    try:
        return create_client(settings.supabase_url, settings.supabase_service_role_key)
    except Exception as exc:
        raise MedicalDocumentStorageError("Private document storage is unavailable.") from exc


class MedicalDocumentStorage:
    """Upload, sign, and remove files without exposing the service-role key."""

    @staticmethod
    def upload(*, storage_key: str, content: bytes, content_type: str) -> None:
        try:
            _client().storage.from_(settings.medical_documents_bucket).upload(
                path=storage_key,
                file=content,
                file_options={
                    "cache-control": "0",
                    "content-type": content_type,
                    "upsert": "false",
                },
            )
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Document upload failed.") from exc

    @staticmethod
    def create_download_url(*, storage_key: str, expires_in: int) -> str:
        try:
            response = _client().storage.from_(settings.medical_documents_bucket).create_signed_url(
                storage_key,
                expires_in,
                {"download": True},
            )
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Document download is unavailable.") from exc
        url = response.get("signedURL") or response.get("signedUrl")
        if not url:
            raise MedicalDocumentStorageError("Document download is unavailable.")
        return url

    @staticmethod
    def download(*, storage_key: str) -> bytes:
        try:
            data = _client().storage.from_(settings.medical_documents_bucket).download(storage_key)
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Document download failed.") from exc
        if not isinstance(data, (bytes, bytearray)) or not data:
            raise MedicalDocumentStorageError("Document download failed.")
        return bytes(data)

    @staticmethod
    def remove(*, storage_key: str) -> None:
        try:
            _client().storage.from_(settings.medical_documents_bucket).remove([storage_key])
        except MedicalDocumentStorageError:
            raise
        except Exception as exc:
            raise MedicalDocumentStorageError("Document removal failed.") from exc
