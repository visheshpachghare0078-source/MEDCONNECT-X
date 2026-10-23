"""Read and update preferences owned by the authenticated user."""

from app.db.session import SessionLocal, init_db
from app.models.user_preference import UserPreference
from app.schemas.preferences import UserPreferencesResponse, UserPreferencesUpdate


class UserPreferenceService:
    @classmethod
    def get(cls, user_id: str) -> UserPreferencesResponse:
        init_db()
        with SessionLocal() as session:
            row = session.get(UserPreference, user_id)
            if row is None:
                row = UserPreference(user_id=user_id)
                session.add(row)
                session.commit()
                session.refresh(row)
            return cls._response(row)

    @classmethod
    def update(cls, user_id: str, payload: UserPreferencesUpdate) -> UserPreferencesResponse:
        init_db()
        with SessionLocal() as session:
            row = session.get(UserPreference, user_id)
            if row is None:
                row = UserPreference(user_id=user_id)
                session.add(row)
            for key, value in payload.model_dump().items():
                setattr(row, key, value)
            session.commit()
            session.refresh(row)
            return cls._response(row)

    @staticmethod
    def _response(row: UserPreference) -> UserPreferencesResponse:
        return UserPreferencesResponse(
            user_id=row.user_id,
            locale=row.locale,
            large_text=row.large_text,
            high_contrast=row.high_contrast,
            appointment_reminders_enabled=row.appointment_reminders_enabled,
            message_notifications_enabled=row.message_notifications_enabled,
            push_notifications_enabled=row.push_notifications_enabled,
        )
