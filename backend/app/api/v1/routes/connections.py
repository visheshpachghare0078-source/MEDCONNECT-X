"""Patient and doctor connection request endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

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
    doctor: User = Depends(require_roles("doctor")),
) -> list[ConnectionResponse]:
    """List pending requests for the signed-in verified doctor."""
    try:
        return CareConnectionService.list_incoming(doctor)
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/connections/requests/outgoing",
    response_model=list[ConnectionResponse],
    tags=["connections"],
)
def list_outgoing_connection_requests(
    patient: User = Depends(require_roles("patient")),
) -> list[ConnectionResponse]:
    """List the signed-in patient's connection request history and status."""
    return CareConnectionService.list_outgoing(patient)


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
    current_user: User = Depends(require_roles("patient", "doctor")),
) -> list[ConnectionResponse]:
    """List accepted care connections belonging to the signed-in user."""
    return CareConnectionService.list_for_user(current_user)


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
