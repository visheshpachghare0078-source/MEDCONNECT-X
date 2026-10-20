"""Authentication endpoints for the API."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.deps import get_bearer_token, get_current_user
from app.core.config import settings
from app.core.rate_limit import enforce_ip_rate_limit
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserCreate
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserCreate, request: Request) -> TokenResponse:
    """Register a new user and immediately issue an access token."""
    enforce_ip_rate_limit(
        request,
        scope="auth.register",
        max_requests=settings.auth_register_rate_limit,
        window_seconds=settings.auth_register_rate_window_seconds,
    )
    try:
        return AuthService.register(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/login", response_model=TokenResponse)
def login_user(payload: LoginRequest, request: Request) -> TokenResponse:
    """Authenticate an existing user and return a token."""
    enforce_ip_rate_limit(
        request,
        scope="auth.login",
        max_requests=settings.auth_login_rate_limit,
        window_seconds=settings.auth_login_rate_window_seconds,
    )
    try:
        return AuthService.login(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout_user(
    current_user: User = Depends(get_current_user),
    token: str = Depends(get_bearer_token),
) -> Response:
    """Revoke the current bearer token so it cannot be reused."""
    try:
        AuthService.logout(current_user, token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
