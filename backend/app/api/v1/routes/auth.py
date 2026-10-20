"""Authentication endpoints for the API."""

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status

from app.core.deps import get_bearer_token, get_current_user
from app.core.config import settings
from app.core.rate_limit import enforce_ip_rate_limit
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    TokenResponse,
    UserCreate,
)
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.services.password_reset_service import PasswordResetService

router = APIRouter()
logger = logging.getLogger(__name__)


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


def _deliver_password_reset(email: str, token: str) -> None:
    try:
        EmailService.send_password_reset_code(email, token)
    except Exception as exc:
        try:
            PasswordResetService.invalidate(token)
        except Exception as invalidate_error:
            logger.error(
                "password_reset_token_invalidation_failed",
                extra={"error_type": type(invalidate_error).__name__},
            )
        logger.warning(
            "password_reset_email_delivery_failed",
            extra={"error_type": type(exc).__name__},
        )


@router.post(
    "/password-reset/request",
    response_model=PasswordResetRequestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
) -> PasswordResetRequestResponse:
    """Queue a reset code while returning the same response for every address."""
    enforce_ip_rate_limit(
        request,
        scope="auth.password_reset_request",
        max_requests=settings.password_reset_request_rate_limit,
        window_seconds=settings.password_reset_request_rate_window_seconds,
    )
    if not settings.password_recovery_email_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password recovery is temporarily unavailable.",
            headers={"Retry-After": "60"},
        )

    reset = PasswordResetService.issue(payload.email)
    if reset is not None:
        email, token = reset
        background_tasks.add_task(_deliver_password_reset, email, token)
    return PasswordResetRequestResponse(
        message="If an account matches that address, reset instructions will be sent."
    )


@router.post("/password-reset/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
) -> Response:
    """Consume an unexpired reset code and invalidate all existing sessions."""
    enforce_ip_rate_limit(
        request,
        scope="auth.password_reset_confirm",
        max_requests=settings.password_reset_confirm_rate_limit,
        window_seconds=settings.password_reset_confirm_rate_window_seconds,
    )
    try:
        PasswordResetService.confirm(payload.token, payload.new_password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset code.",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
