"""User profile endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.profile import ProfileCreate, ProfileResponse
from app.schemas.preferences import UserPreferencesResponse, UserPreferencesUpdate
from app.services.profile_service import ProfileService
from app.services.user_preference_service import UserPreferenceService

router = APIRouter()


@router.get("/profile", response_model=ProfileResponse)
def get_profile(current_user: User = Depends(get_current_user)) -> ProfileResponse:
    """Fetch the authenticated user's profile."""
    try:
        return ProfileService.get_profile(current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/profile", response_model=ProfileResponse, status_code=status.HTTP_201_CREATED)
def upsert_profile(payload: ProfileCreate, current_user: User = Depends(get_current_user)) -> ProfileResponse:
    """Create or update the authenticated user's profile."""
    return ProfileService.save_profile(current_user.id, payload)


@router.get("/preferences", response_model=UserPreferencesResponse)
def get_preferences(current_user: User = Depends(get_current_user)) -> UserPreferencesResponse:
    return UserPreferenceService.get(current_user.id)


@router.put("/preferences", response_model=UserPreferencesResponse)
def update_preferences(
    payload: UserPreferencesUpdate,
    current_user: User = Depends(get_current_user),
) -> UserPreferencesResponse:
    return UserPreferenceService.update(current_user.id, payload)
