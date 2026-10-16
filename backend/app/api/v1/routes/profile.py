"""User profile endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.profile import ProfileCreate, ProfileResponse
from app.services.profile_service import ProfileService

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
