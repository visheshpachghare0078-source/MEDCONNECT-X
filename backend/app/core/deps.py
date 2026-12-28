"""Shared FastAPI dependency helpers."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status

from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models.revoked_access_token import RevokedAccessToken
from app.models.user import User
from app.repositories.user_repository import UserRepository


def get_bearer_token(authorization: str = Header(..., alias="Authorization")) -> str:
    """Read a bearer token from the Authorization header."""
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authorization header.")
    return token.strip()


def get_current_user(token: str = Depends(get_bearer_token)) -> User:
    """Resolve an active user from a signed, unrevoked access token."""
    try:
        payload = decode_access_token(token)
    except Exception as exc:  # pragma: no cover - validation branch
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.") from exc

    with SessionLocal() as session:
        if session.get(RevokedAccessToken, payload["jti"]) is not None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.")
        user_id = payload["sub"]
        user = UserRepository(session).get_by_id(user_id)
        if user is None or user.deleted_at is not None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
        if not getattr(user, "is_active", True):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account has been deactivated.",
            )
        if user.role == "admin" and not user.mfa_secret_encrypted:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Administrator MFA is not configured.",
            )
        if payload.get("ver", 0) != user.auth_token_version:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token.")
        return user


def require_roles(*allowed_roles: str):
    """Build a dependency that limits a route to the supplied user roles."""

    def role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user

    return role_dependency
