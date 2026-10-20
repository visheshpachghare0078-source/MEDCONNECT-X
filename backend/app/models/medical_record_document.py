"""Private file metadata attached to a patient-owned medical record."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MedicalRecordDocument(Base):
    """Metadata for a document whose bytes live in private object storage."""

    __tablename__ = "medical_record_documents"
    __table_args__ = (
        Index("ix_medical_record_documents_expiry", "expires_at"),
        Index("ix_medical_record_documents_record", "medical_record_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    medical_record_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_records.id", ondelete="CASCADE"),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
