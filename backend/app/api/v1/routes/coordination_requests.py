"""Category-only care coordination request intake and admin queue."""

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select

from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.db.session import SessionLocal, init_db
from app.ml.request_category_classifier import MODEL_VERSION
from app.ml.request_category_feedback import read_suggestion_token
from app.models.coordination_request import CoordinationRequest
from app.models.user import User
from app.services.audit_service import AuditService

router = APIRouter()
Category = Literal[
    "appointment_change",
    "records_documents",
    "account_connection",
    "prescription_records",
]
RequestStatus = Literal["received", "in_review", "completed", "declined"]


class CreateRequest(BaseModel):
    category: Category
    suggestion_token: str | None = None


class ReviewRequest(BaseModel):
    status: Literal["in_review", "completed", "declined"]


def _serialize(item: CoordinationRequest) -> dict[str, object]:
    return {
        "id": item.id,
        "user_id": item.user_id,
        "category": item.category,
        "suggested_category": item.suggested_category,
        "model_version": item.model_version,
        "status": item.status,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "reviewer_user_id": item.reviewer_user_id,
    }


@router.post("/coordination-requests", status_code=status.HTTP_201_CREATED, tags=["coordination"])
def create_request(
    payload: CreateRequest,
    patient: User = Depends(require_roles("patient")),
) -> dict[str, object]:
    """Persist the patient-confirmed category only; never accept/store their typed text."""
    enforce_user_rate_limit(
        patient.id,
        scope="coordination.request_create",
        max_requests=10,
        window_seconds=3600,
    )
    feedback = (
        read_suggestion_token(payload.suggestion_token, user_id=patient.id)
        if payload.suggestion_token
        else None
    )
    if payload.suggestion_token and feedback is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The category suggestion expired. Please request a new suggestion.",
        )
    init_db()
    with SessionLocal() as session:
        item = CoordinationRequest(
            id=str(uuid4()),
            user_id=patient.id,
            category=payload.category,
            suggested_category=feedback["category"] if feedback else None,
            model_version=MODEL_VERSION if feedback else None,
            status="received",
        )
        session.add(item)
        AuditService.record(
            session,
            actor_user_id=patient.id,
            action="coordination_request.created",
            resource_type="coordination_request",
            resource_id=item.id,
        )
        session.commit()
        session.refresh(item)
        return _serialize(item)


@router.get("/coordination-requests", tags=["coordination"])
def list_my_requests(
    limit: int = Query(default=100, ge=1, le=200),
    patient: User = Depends(require_roles("patient")),
) -> list[dict[str, object]]:
    """Return only the authenticated patient's own coordination request statuses."""
    enforce_user_rate_limit(
        patient.id,
        scope="coordination.request_list",
        max_requests=60,
        window_seconds=60,
    )
    init_db()
    with SessionLocal() as session:
        rows = session.scalars(
            select(CoordinationRequest)
            .where(CoordinationRequest.user_id == patient.id)
            .order_by(CoordinationRequest.created_at.desc(), CoordinationRequest.id.desc())
            .limit(limit)
        ).all()
        return [_serialize(row) for row in rows]


@router.get("/admin/coordination-requests", tags=["admin coordination"])
def list_requests(
    request_status: RequestStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    admin: User = Depends(require_roles("admin")),
) -> list[dict[str, object]]:
    enforce_user_rate_limit(
        admin.id,
        scope="admin.coordination_request_list",
        max_requests=60,
        window_seconds=60,
    )
    init_db()
    with SessionLocal() as session:
        query = select(CoordinationRequest)
        if request_status:
            query = query.where(CoordinationRequest.status == request_status)
        rows = session.scalars(
            query.order_by(
                CoordinationRequest.created_at.desc(),
                CoordinationRequest.id.desc(),
            ).limit(limit)
        ).all()
        AuditService.record(
            session,
            actor_user_id=admin.id,
            action="coordination_request.collection_read",
            resource_type="coordination_request_collection",
        )
        session.commit()
        return [_serialize(row) for row in rows]


@router.patch("/admin/coordination-requests/{request_id}", tags=["admin coordination"])
def review_request(
    request_id: str,
    payload: ReviewRequest,
    admin: User = Depends(require_roles("admin")),
) -> dict[str, object]:
    enforce_user_rate_limit(
        admin.id,
        scope="admin.coordination_request_review",
        max_requests=30,
        window_seconds=60,
    )
    init_db()
    with SessionLocal() as session:
        item = session.get(CoordinationRequest, request_id)
        if item is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
        if item.status not in {"received", "in_review"}:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This request is already resolved.")
        if item.status == "received" and payload.status != "in_review":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Start review before resolving this request.")
        item.status = payload.status
        item.reviewer_user_id = admin.id
        item.updated_at = datetime.now(timezone.utc)
        AuditService.record(
            session,
            actor_user_id=admin.id,
            action=f"coordination_request.{payload.status}",
            resource_type="coordination_request",
            resource_id=item.id,
        )
        session.commit()
        session.refresh(item)
        return _serialize(item)
