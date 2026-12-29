"""Authenticated user data-rights request intake and restricted admin queue."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.privacy_requests import (
    AdminPrivacyRequestResponse,
    DataExportResponse,
    PrivacyRequestCreate,
    PrivacyRequestFulfil,
    PrivacyRequestResponse,
    PrivacyRequestReview,
)
from app.services.privacy_fulfillment_service import PrivacyFulfillmentService
from app.services.privacy_request_service import PrivacyRequestService

router = APIRouter()


@router.post(
    "/privacy/requests",
    response_model=PrivacyRequestResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["privacy"],
)
def create_privacy_request(
    payload: PrivacyRequestCreate,
    user: User = Depends(require_roles("patient", "doctor")),
) -> PrivacyRequestResponse:
    """Create a structured request; the payload intentionally has no free text."""
    enforce_user_rate_limit(
        user.id, scope="privacy.request_create", max_requests=5, window_seconds=3600
    )
    return PrivacyRequestService.create(
        user_id=user.id,
        request_type=payload.request_type,
        description=payload.description,
    )


@router.get("/privacy/requests", response_model=list[PrivacyRequestResponse], tags=["privacy"])
def list_own_privacy_requests(
    user: User = Depends(require_roles("patient", "doctor")),
) -> list[PrivacyRequestResponse]:
    """Return only the authenticated user's requests."""
    return PrivacyRequestService.list_for_user(user_id=user.id)


@router.get(
    "/privacy/requests/{request_id}/export",
    response_model=DataExportResponse,
    tags=["privacy"],
)
def download_own_export(
    request_id: str,
    user: User = Depends(require_roles("patient", "doctor")),
) -> DataExportResponse:
    """Download the completed data export for an access request the user owns.

    The export is regenerated on each call from the current database state and is
    only accessible once the admin has fulfilled the request (status='completed' and
    export_completed_at is set).
    """
    enforce_user_rate_limit(
        user.id, scope="privacy.export_download", max_requests=10, window_seconds=3600
    )
    try:
        return PrivacyRequestService.get_export_for_user(
            user_id=user.id, request_id=request_id
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/admin/privacy-requests",
    response_model=list[AdminPrivacyRequestResponse],
    tags=["privacy"],
)
def list_privacy_requests(
    request_status: str | None = Query(default=None, alias="status", pattern="^(received|in_review|completed|declined)$"),
    limit: int = Query(default=100, ge=1, le=500),
    after_created_at: datetime | None = Query(default=None),
    after_request_id: str | None = Query(default=None, min_length=1, max_length=64),
    admin: User = Depends(require_roles("admin")),
) -> list[AdminPrivacyRequestResponse]:
    """Let MFA-protected administrators view the minimal request queue."""
    enforce_user_rate_limit(
        admin.id, scope="admin.privacy_request_list", max_requests=60, window_seconds=60
    )
    if (after_created_at is None) != (after_request_id is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="after_created_at and after_request_id must be provided together.",
        )
    if after_created_at is not None and after_created_at.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="after_created_at must include a timezone.",
        )
    return [
        AdminPrivacyRequestResponse.model_validate(row)
        for row in PrivacyRequestService.list_for_admin(
            status_filter=request_status,
            limit=limit,
            after_created_at=after_created_at,
            after_request_id=after_request_id,
        )
    ]


@router.patch(
    "/admin/privacy-requests/{request_id}",
    response_model=PrivacyRequestResponse,
    tags=["privacy"],
)
def review_privacy_request(
    request_id: str,
    payload: PrivacyRequestReview,
    admin: User = Depends(require_roles("admin")),
) -> PrivacyRequestResponse:
    """Record handling state, without silently modifying or deleting clinical data."""
    enforce_user_rate_limit(
        admin.id, scope="admin.privacy_request_review", max_requests=30, window_seconds=60
    )
    try:
        result = PrivacyRequestService.review(
            request_id=request_id,
            reviewer_user_id=admin.id,
            next_status=payload.status,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    return result


@router.post(
    "/admin/privacy-requests/{request_id}/fulfil",
    response_model=PrivacyRequestResponse,
    tags=["privacy"],
)
def fulfil_privacy_request(
    request_id: str,
    payload: PrivacyRequestFulfil,
    admin: User = Depends(require_roles("admin")),
) -> PrivacyRequestResponse:
    """Execute the requested fulfilment action and mark the request completed.

    - ``generate_export``   – collects the user's data and marks the access request
                              completed; the user can then call the export download
                              endpoint.
    - ``fulfil_deletion``   – anonymises the user's PII and invalidates all sessions.
    - ``fulfil_correction`` – marks the correction completed after the operator has
                              applied it manually.
    """
    enforce_user_rate_limit(
        admin.id, scope="admin.privacy_request_fulfil", max_requests=20, window_seconds=60
    )
    try:
        if payload.action == "generate_export":
            result, _ = PrivacyFulfillmentService.generate_export(
                request_id=request_id,
                reviewer_user_id=admin.id,
                admin_notes=payload.admin_notes,
            )
            return result
        elif payload.action == "fulfil_deletion":
            return PrivacyFulfillmentService.fulfil_deletion(
                request_id=request_id,
                reviewer_user_id=admin.id,
                admin_notes=payload.admin_notes,
            )
        elif payload.action == "fulfil_correction":
            return PrivacyFulfillmentService.fulfil_correction(
                request_id=request_id,
                reviewer_user_id=admin.id,
                admin_notes=payload.admin_notes,
            )
        # Pydantic validates the action literal, so this branch is unreachable.
        raise HTTPException(  # pragma: no cover
            status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown fulfilment action."
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

