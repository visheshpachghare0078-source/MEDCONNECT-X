"""Experimental, radiologist-reviewed CT screening studies."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CtStudy(Base):
    __tablename__ = "ct_studies"
    __table_args__ = (
        Index("ix_ct_studies_patient_created", "patient_id", "created_at"),
        Index("ix_ct_studies_doctor_created", "uploaded_by_user_id", "created_at"),
        Index("ix_ct_studies_expiry", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    uploaded_by_user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    file_storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    body_region: Mapped[str] = mapped_column(String(64), default="chest", nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    model_outputs: Mapped[list[dict[str, object]] | None] = mapped_column(JSON, nullable=True)
    analysis_status: Mapped[str] = mapped_column(String(32), nullable=False)
    quality_warning: Mapped[str | None] = mapped_column(Text, nullable=True)
    radiologist_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_findings: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    radiologist_interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)
    radiologist_comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    final_report_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("medical_records.id", ondelete="SET NULL"), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
