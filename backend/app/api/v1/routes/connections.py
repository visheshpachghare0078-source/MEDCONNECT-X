"""Patient and doctor connection request endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.connections import (
    ConnectionDecision,
    ConnectionRequestCreate,
    ConnectionResponse,
)
from app.services.care_connection_service import CareConnectionService
from app.services.errors import ConflictError, ResourceNotFoundError

router = APIRouter()


@router.post(
    "/connections/requests",
    response_model=ConnectionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["connections"],
)
def create_connection_request(
    payload: ConnectionRequestCreate,
    patient: User = Depends(require_roles("patient")),
) -> ConnectionResponse:
    """Ask a verified doctor to establish a care connection."""
    try:
        return CareConnectionService.create_request(patient, payload.doctor_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/connections/requests/incoming",
    response_model=list[ConnectionResponse],
    tags=["connections"],
)
def list_incoming_connection_requests(
    limit: int = Query(default=50, ge=1, le=100),
    after_requested_at: datetime | None = Query(default=None),
    after_connection_id: str | None = Query(default=None, min_length=1, max_length=64),
    doctor: User = Depends(require_roles("doctor")),
) -> list[ConnectionResponse]:
    """List pending requests for the signed-in verified doctor."""
    try:
        _validate_cursor(after_requested_at, after_connection_id, "after")
        return CareConnectionService.list_incoming(
            doctor,
            limit=limit,
            after_requested_at=after_requested_at,
            after_connection_id=after_connection_id,
        )
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/connections/requests/outgoing",
    response_model=list[ConnectionResponse],
    tags=["connections"],
)
def list_outgoing_connection_requests(
    limit: int = Query(default=50, ge=1, le=100),
    before_requested_at: datetime | None = Query(default=None),
    before_connection_id: str | None = Query(default=None, min_length=1, max_length=64),
    patient: User = Depends(require_roles("patient")),
) -> list[ConnectionResponse]:
    """List the signed-in patient's connection request history and status."""
    _validate_cursor(before_requested_at, before_connection_id, "before")
    return CareConnectionService.list_outgoing(
        patient,
        limit=limit,
        before_requested_at=before_requested_at,
        before_connection_id=before_connection_id,
    )


@router.patch(
    "/connections/requests/{request_id}",
    response_model=ConnectionResponse,
    tags=["connections"],
)
def respond_to_connection_request(
    request_id: str,
    payload: ConnectionDecision,
    doctor: User = Depends(require_roles("doctor")),
) -> ConnectionResponse:
    """Accept or reject one of the signed-in doctor's pending requests."""
    try:
        return CareConnectionService.respond(doctor, request_id, payload.decision)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/connections",
    response_model=list[ConnectionResponse],
    tags=["connections"],
)
def list_my_connections(
    limit: int = Query(default=50, ge=1, le=100),
    before_requested_at: datetime | None = Query(default=None),
    before_connection_id: str | None = Query(default=None, min_length=1, max_length=64),
    current_user: User = Depends(require_roles("patient", "doctor")),
) -> list[ConnectionResponse]:
    """List accepted care connections belonging to the signed-in user."""
    _validate_cursor(before_requested_at, before_connection_id, "before")
    return CareConnectionService.list_for_user(
        current_user,
        limit=limit,
        before_requested_at=before_requested_at,
        before_connection_id=before_connection_id,
    )


@router.delete(
    "/connections/{connection_id}",
    response_model=ConnectionResponse,
    tags=["connections"],
)
def revoke_connection(
    connection_id: str,
    current_user: User = Depends(require_roles("patient", "doctor")),
) -> ConnectionResponse:
    """Revoke a pending request or an accepted care connection."""
    try:
        return CareConnectionService.revoke(current_user, connection_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


def _validate_cursor(
    timestamp: datetime | None,
    item_id: str | None,
    direction: str,
) -> None:
    if (timestamp is None) != (item_id is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{direction}_requested_at and {direction}_connection_id must be provided together.",
        )
    if timestamp is not None and timestamp.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cursor timestamps must include a timezone.",
        )
