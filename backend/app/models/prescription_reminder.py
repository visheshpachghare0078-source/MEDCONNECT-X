"""Scheduled daily push reminders for doctor-authored medication prescriptions."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PrescriptionReminder(Base):
    __tablename__ = "prescription_reminders"
    __table_args__ = (
        UniqueConstraint(
            "prescription_id",
            "reminder_date",
            name="uq_prescription_reminder_day",
        ),
        Index("ix_prescription_reminders_due", "sent_at", "scheduled_for"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    prescription_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("prescriptions.id", ondelete="CASCADE"), nullable=False
    )
    patient_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medication_name: Mapped[str] = mapped_column(String(160), nullable=False)
    dosage: Mapped[str] = mapped_column(String(120), nullable=False)
    reminder_date: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
