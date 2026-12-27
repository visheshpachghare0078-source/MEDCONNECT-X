"""Authorized upload, listing, download-link, and retention workflows."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.medical_record import MedicalRecord
from app.models.medical_record_document import MedicalRecordDocument
from app.models.xray_study import XrayStudy
from app.models.user import User
from app.schemas.medical_documents import (
    MedicalRecordDocumentLinkResponse,
    MedicalRecordDocumentResponse,
)
from app.services.audit_service import AuditService
from app.services.errors import (
    InvalidMedicalDocumentError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentPurgeIncompleteError,
    MedicalDocumentStorageError,
    MedicalDocumentTooLargeError,
    ResourceNotFoundError,
)
from app.services.medical_document_storage import MedicalDocumentStorage
from app.services.medical_document_scanner import MedicalDocumentScanner


_SUPPORTED_DOCUMENTS = {
    "application/pdf": (b"%PDF-", ".pdf"),
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
}


class MedicalDocumentService:
    """Keep authorization in the API service before issuing any storage access."""

    @classmethod
    def upload(
        cls,
        patient: User,
        *,
        medical_record_id: str,
        content_type: str | None,
        content: bytes,
    ) -> MedicalRecordDocumentResponse:
        init_db()
        with SessionLocal() as session:
            record = session.get(MedicalRecord, medical_record_id)
            if record is None:
                raise ResourceNotFoundError("Medical record not found.")
            cls._authorized_record(session, patient, medical_record_id)

            normalized_type = (content_type or "").lower().strip()
            if normalized_type not in _SUPPORTED_DOCUMENTS:
                raise InvalidMedicalDocumentError("Only PDF, JPEG, and PNG documents are accepted.")
            if len(content) > settings.medical_document_max_bytes:
                raise MedicalDocumentTooLargeError("Document exceeds the configured size limit.")
            signature, extension = _SUPPORTED_DOCUMENTS[normalized_type]
            if not content.startswith(signature):
                raise InvalidMedicalDocumentError("The file content does not match its declared format.")

            document_id = str(uuid4())
            storage_key = f"{uuid4().hex}{extension}"
            now = datetime.now(timezone.utc)
            expires_at = (
                now + timedelta(days=settings.medical_document_retention_days)
                if settings.medical_document_retention_days > 0
                else None
            )

            record_id = record.id

        if not settings.medical_document_storage_configured:
            raise MedicalDocumentStorageError("Private document storage is not configured.")
        staging_scan_bypassed = (
            settings.environment.lower() == "staging"
            and not settings.medical_document_scan_enabled
        )
        if not staging_scan_bypassed:
            try:
                MedicalDocumentScanner.scan(content)
            except MedicalDocumentMalwareDetectedError:
                with SessionLocal() as session:
                    AuditService.record(
                        session,
                        actor_user_id=patient.id,
                        action="medical_record_document.rejected_malware",
                        resource_type="medical_record",
                        resource_id=record_id,
                    )
                    session.commit()
                raise
        MedicalDocumentStorage.upload(
            storage_key=storage_key,
            content=content,
            content_type=normalized_type,
        )
        document = MedicalRecordDocument(
            id=document_id,
            medical_record_id=record_id,
            storage_key=storage_key,
            content_type=normalized_type,
            size_bytes=len(content),
            created_at=now,
            expires_at=expires_at,
        )
        try:
            with SessionLocal() as session:
                persisted_record = session.get(MedicalRecord, record_id)
                if persisted_record is None:
                    raise ResourceNotFoundError("Medical record not found.")
                cls._authorized_record(session, patient, medical_record_id)
                session.add(document)
                AuditService.record(
                    session,
                    actor_user_id=patient.id,
                    action="medical_record_document.uploaded",
                    resource_type="medical_record_document",
                    resource_id=document.id,
                )
                session.commit()
                session.refresh(document)
                return cls._response(document)
        except Exception:
            try:
                MedicalDocumentStorage.remove(storage_key=storage_key)
            except MedicalDocumentStorageError:
                pass
            raise

    @classmethod
    def list_for_record(
        cls, actor: User, *, medical_record_id: str
    ) -> list[MedicalRecordDocumentResponse]:
        init_db()
        with SessionLocal() as session:
            cls._authorized_record(session, actor, medical_record_id)
            documents = (
                session.query(MedicalRecordDocument)
                .filter(MedicalRecordDocument.medical_record_id == medical_record_id)
                .filter(
                    or_(
                        MedicalRecordDocument.expires_at.is_(None),
                        MedicalRecordDocument.expires_at > datetime.now(timezone.utc),
                    )
                )
                .order_by(MedicalRecordDocument.created_at.desc(), MedicalRecordDocument.id.desc())
                .all()
            )
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="medical_record_document.collection_read",
                resource_type="medical_record_document_collection",
                resource_id=medical_record_id,
            )
            session.commit()
            return [cls._response(document) for document in documents]

    @classmethod
    def create_download_link(
        cls,
        actor: User,
        *,
        medical_record_id: str,
        document_id: str,
    ) -> MedicalRecordDocumentLinkResponse:
        init_db()
        with SessionLocal() as session:
            cls._authorized_record(session, actor, medical_record_id)
            document = (
                session.query(MedicalRecordDocument)
                .filter(
                    MedicalRecordDocument.id == document_id,
                    MedicalRecordDocument.medical_record_id == medical_record_id,
                    or_(
                        MedicalRecordDocument.expires_at.is_(None),
                        MedicalRecordDocument.expires_at > datetime.now(timezone.utc),
                    ),
                )
                .one_or_none()
            )
            if document is None:
                raise ResourceNotFoundError("Medical document not found.")

            ttl = settings.medical_document_signed_url_ttl_seconds
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
            url = MedicalDocumentStorage.create_download_url(
                storage_key=document.storage_key,
                expires_in=ttl,
            )
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="medical_record_document.download_link_created",
                resource_type="medical_record_document",
                resource_id=document.id,
            )
            session.commit()
            return MedicalRecordDocumentLinkResponse(
                url=url,
                expires_at=expires_at,
            )

    @classmethod
    def purge_expired(cls, *, limit: int = 100) -> int:
        """Remove at most `limit` expired files; failed storage removals remain retryable."""
        if not 1 <= limit <= 1000:
            raise ValueError("Purge limit must be between 1 and 1000.")
        if not settings.medical_document_storage_configured:
            raise MedicalDocumentStorageError("Private document storage is not configured.")
        init_db()
        now = datetime.now(timezone.utc)
        removed = 0
        failures = 0
        with SessionLocal() as session:
            candidates = (
                session.query(MedicalRecordDocument)
                .filter(MedicalRecordDocument.expires_at.is_not(None))
                .filter(MedicalRecordDocument.expires_at <= now)
                .order_by(MedicalRecordDocument.expires_at, MedicalRecordDocument.id)
                .limit(limit)
                .all()
            )
            for document in candidates:
                try:
                    MedicalDocumentStorage.remove(storage_key=document.storage_key)
                except MedicalDocumentStorageError:
                    failures += 1
                    continue
                session.delete(document)
                removed += 1
            remaining = limit - len(candidates)
            if remaining > 0:
                expired_studies = (
                    session.query(XrayStudy)
                    .filter(XrayStudy.expires_at.is_not(None))
                    .filter(XrayStudy.expires_at <= now)
                    .order_by(XrayStudy.expires_at, XrayStudy.id)
                    .limit(remaining)
                    .all()
                )
                for study in expired_studies:
                    try:
                        MedicalDocumentStorage.remove(
                            storage_key=study.image_storage_key
                        )
                    except MedicalDocumentStorageError:
                        failures += 1
                        continue
                    session.delete(study)
                    removed += 1
            session.commit()
        if failures:
            raise MedicalDocumentPurgeIncompleteError(
                f"Expired medical-document cleanup was incomplete: {removed} removed, "
                f"{failures} failed; failed objects remain retryable."
            )
        return removed

    @staticmethod
    def _authorized_record(
        session: Session, actor: User, medical_record_id: str
    ) -> MedicalRecord:
        record = session.get(MedicalRecord, medical_record_id)
        if record is None:
            raise ResourceNotFoundError("Medical record not found.")
        if actor.role == "patient" and record.patient_id == actor.id:
            return record
        if actor.role == "doctor":
            connection = (
                session.query(CareConnection)
                .filter(
                    CareConnection.patient_id == record.patient_id,
                    CareConnection.doctor_id == actor.id,
                    CareConnection.status == "accepted",
                )
                .first()
            )
            if connection is not None:
                return record
        raise ResourceNotFoundError("Medical record not found.")

    @staticmethod
    def _response(document: MedicalRecordDocument) -> MedicalRecordDocumentResponse:
        return MedicalRecordDocumentResponse(
            id=document.id,
            medical_record_id=document.medical_record_id,
            content_type=document.content_type,
            size_bytes=document.size_bytes,
            created_at=document.created_at,
        )
