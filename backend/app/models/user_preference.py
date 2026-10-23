"""User-owned display, accessibility, and notification preferences."""

from sqlalchemy import Boolean, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserPreference(Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    locale: Mapped[str] = mapped_column(String(8), nullable=False, default="en", server_default="en")
    large_text: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    high_contrast: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    appointment_reminders_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    message_notifications_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    push_notifications_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
