"""Database-backed fixed-window rate limits for sensitive API operations."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import time
from functools import lru_cache
from threading import Lock

from fastapi import HTTPException, Request, status
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import SessionLocal, engine, init_db
from app.middleware.request_logging import configure_security_logger
from app.models.rate_limit_bucket import RateLimitBucket

_cleanup_lock = Lock()
_next_cleanup_at = 0.0
_bucket_retention_seconds = 24 * 60 * 60
_cleanup_interval_seconds = 60 * 60


@lru_cache(maxsize=8)
def _trusted_proxy_networks(raw_value: str) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    return tuple(
        ipaddress.ip_network(entry.strip(), strict=False)
        for entry in raw_value.split(",")
        if entry.strip()
    )


def _is_trusted_proxy(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return any(address in network for network in _trusted_proxy_networks(settings.trusted_proxy_ips))


def _client_ip(request: Request) -> str:
    """Use forwarded client data only when the direct peer is explicitly trusted."""
    if request.client is None:
        return "unknown"

    peer = request.client.host
    try:
        peer_address = ipaddress.ip_address(peer)
    except ValueError:
        return peer
    if not _is_trusted_proxy(peer_address):
        return str(peer_address)

    forwarded = request.headers.get("x-forwarded-for")
    if not forwarded:
        return str(peer_address)
    try:
        chain = [ipaddress.ip_address(item.strip()) for item in forwarded.split(",")]
    except ValueError:
        return str(peer_address)

    for address in reversed(chain):
        if not _is_trusted_proxy(address):
            return str(address)
    return str(peer_address)


def _hashed_identity(scope: str, identity: str) -> str:
    secret = settings.jwt_secret
    if not secret:
        raise RuntimeError("JWT_SECRET is required to protect rate-limit identity hashes.")
    value = f"{scope}\0{identity}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), value, hashlib.sha256).hexdigest()


def _claim_cleanup_slot() -> bool:
    global _next_cleanup_at
    now = time.monotonic()
    with _cleanup_lock:
        if now < _next_cleanup_at:
            return False
        _next_cleanup_at = now + _cleanup_interval_seconds
        return True


def enforce_ip_rate_limit(
    request: Request,
    *,
    scope: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    """Limit a public operation by client IP without persisting the raw address."""
    _enforce_rate_limit(
        scope=scope,
        identity=_client_ip(request),
        max_requests=max_requests,
        window_seconds=window_seconds,
    )


def enforce_user_rate_limit(
    user_id: str,
    *,
    scope: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    """Limit an authenticated operation by application user ID."""
    _enforce_rate_limit(
        scope=scope,
        identity=user_id,
        max_requests=max_requests,
        window_seconds=window_seconds,
    )


def _enforce_rate_limit(
    *,
    scope: str,
    identity: str,
    max_requests: int,
    window_seconds: int,
) -> None:
    now = int(time.time())
    window_start = now - now % window_seconds
    key_hash = _hashed_identity(scope, identity)
    dialect = engine.dialect.name
    if dialect == "postgresql":
        insert = postgres_insert
    elif dialect == "sqlite":
        insert = sqlite_insert
    else:
        raise RuntimeError(f"Rate limiting does not support database dialect: {dialect}")

    try:
        init_db()
        with SessionLocal() as session:
            if _claim_cleanup_slot():
                session.execute(
                    delete(RateLimitBucket).where(
                        RateLimitBucket.window_start < now - _bucket_retention_seconds
                    )
                )

            statement = insert(RateLimitBucket).values(
                key_hash=key_hash,
                scope=scope,
                window_start=window_start,
                request_count=1,
            )
            statement = statement.on_conflict_do_update(
                index_elements=[
                    RateLimitBucket.key_hash,
                    RateLimitBucket.scope,
                    RateLimitBucket.window_start,
                ],
                set_={
                    "request_count": case(
                        (
                            RateLimitBucket.request_count < max_requests + 2,
                            RateLimitBucket.request_count + 1,
                        ),
                        else_=max_requests + 2,
                    )
                },
            )
            count = session.execute(
                statement.returning(RateLimitBucket.request_count)
            ).scalar_one_or_none()
            session.commit()
    except SQLAlchemyError as exc:
        # Fail closed: an unavailable counter store must not silently disable limits.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Request protection is temporarily unavailable.",
            headers={"Retry-After": "5"},
        ) from exc

    if count is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Request protection is temporarily unavailable.",
            headers={"Retry-After": "5"},
        )
    if count > max_requests:
        retry_after = max(1, window_start + window_seconds - now)
        if count == max_requests + 1:
            configure_security_logger().warning(
                "security.rate_limit.threshold_exceeded",
                extra={
                    "security_scope": scope,
                    "identity_hash": _hashed_identity(
                        scope, f"{identity}\0{window_start}"
                    ),
                    "threshold": max_requests,
                    "window_seconds": window_seconds,
                    "retry_after_seconds": retry_after,
                },
            )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )
