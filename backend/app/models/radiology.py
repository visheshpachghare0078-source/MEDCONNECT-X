"""Persistence models for radiology technicians, X-ray uploads, and verified reports."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TechnicianProfile(Base):
    """Profile and credential verification state for a radiology technician."""

    __tablename__ = "technician_profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    mobile_number: Mapped[str] = mapped_column(String(32), nullable=False)
    qualification: Mapped[str] = mapped_column(String(255), nullable=False)
    diagnostic_centre: Mapped[str] = mapped_column(String(255), nullable=False)
    certification_document_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class DoctorTechnicianConnection(Base):
    """Connection between a doctor/radiologist and a verified radiology technician."""

    __tablename__ = "doctor_technician_connections"
    __table_args__ = (
        Index("ix_doc_tech_doctor_status", "doctor_id", "status"),
        Index("ix_doc_tech_tech_status", "technician_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    doctor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    technician_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    initiated_by: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RadiologyCaseAuthorization(Base):
    """Explicit authorization allowing a connected technician to upload scans for a patient."""

    __tablename__ = "radiology_case_authorizations"
    __table_args__ = (
        Index("ix_rad_auth_tech_patient", "technician_id", "patient_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    doctor_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    technician_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    scan_type: Mapped[str] = mapped_column(String(64), default="chest_xray", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class RadiologySubmission(Base):
    """Medical imaging submission (patient-uploaded or technician-uploaded) awaiting/after review."""

    __tablename__ = "radiology_submissions"
    __table_args__ = (
        Index("ix_rad_sub_radiologist_created", "assigned_radiologist_id", "created_at"),
        Index("ix_rad_sub_patient_created", "patient_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    assigned_radiologist_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    uploaded_by_user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    upload_source: Mapped[str] = mapped_column(String(32), nullable=False)
    scan_type: Mapped[str] = mapped_column(String(64), default="chest_xray", nullable=False)
    scan_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    image_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    ai_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    ai_findings_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(32), default="pending_review", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class RadiologyReport(Base):
    """Radiologist-verified final imaging report."""

    __tablename__ = "radiology_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    submission_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("radiology_submissions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    radiologist_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    confirmed_findings_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
