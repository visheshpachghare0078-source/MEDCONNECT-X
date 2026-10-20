"""Text chat endpoints for accepted care connections."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatMessageResponse
from app.services.chat_service import ChatService
from app.services.errors import ResourceNotFoundError

router = APIRouter()


@router.get(
    "/connections/{connection_id}/messages",
    response_model=list[ChatMessageResponse],
    tags=["chat"],
)
def list_messages(
    connection_id: str,
    limit: int = Query(default=100, ge=1, le=100),
    user: User = Depends(require_roles("patient", "doctor")),
) -> list[ChatMessageResponse]:
    try:
        return ChatService.list_messages(user, connection_id, limit=limit)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/connections/{connection_id}/messages",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["chat"],
)
def send_message(
    connection_id: str,
    payload: ChatMessageCreate,
    user: User = Depends(require_roles("patient", "doctor")),
) -> ChatMessageResponse:
    enforce_user_rate_limit(
        user.id,
        scope="chat.message_send",
        max_requests=settings.chat_send_user_rate_limit,
        window_seconds=settings.chat_send_user_rate_window_seconds,
    )
    try:
        return ChatService.send_message(user, connection_id, payload.body)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
