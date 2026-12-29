"""Text chat endpoints for accepted care connections."""

import json
from datetime import datetime

import jwt
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, WebSocket, WebSocketDisconnect, status
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.deps import get_current_user, require_roles
from app.core.security import decode_access_token
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.chat import ChatAttachmentOption, ChatMessageCreate, ChatMessageResponse, ChatReadResponse
from app.services.chat_realtime import chat_realtime
from app.services.chat_service import ChatService, MAX_AUDIO_MESSAGE_BYTES
from app.services.audio_transcription_service import transcribe_audio
from app.services.errors import ResourceNotFoundError

router = APIRouter()


@router.websocket("/connections/{connection_id}/messages/realtime")
async def realtime_messages(websocket: WebSocket, connection_id: str) -> None:
    """Push new messages to an accepted participant using a bearer header."""
    authorization = websocket.headers.get("authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        await websocket.close(code=4401)
        return
    try:
        claims = await run_in_threadpool(decode_access_token, token.strip())
        user = await run_in_threadpool(get_current_user, token.strip())
        # The history use case enforces accepted-connection participant access.
        await run_in_threadpool(ChatService.list_messages, user, connection_id, limit=1)
    except (HTTPException, ResourceNotFoundError, jwt.PyJWTError, ValueError):
        await websocket.close(code=4403)
        return

    await websocket.accept()
    await chat_realtime.subscribe(
        connection_id,
        user.id,
        claims["jti"],
        claims["exp"],
        claims.get("ver", 0),
        websocket,
    )
    try:
        while True:
            text = await websocket.receive_text()
            try:
                payload = json.loads(text)
                if isinstance(payload, dict) and payload.get("type") == "typing":
                    await chat_realtime.publish(
                        connection_id,
                        {
                            "type": "typing",
                            "connection_id": connection_id,
                            "user_id": user.id,
                            "user_name": user.full_name,
                        },
                    )
            except Exception:
                pass
    except WebSocketDisconnect:
        pass
    finally:
        await chat_realtime.unsubscribe(connection_id, websocket)


@router.get(
    "/connections/{connection_id}/messages",
    response_model=list[ChatMessageResponse],
    tags=["chat"],
)
def list_messages(
    connection_id: str,
    limit: int = Query(default=100, ge=1, le=100),
    before_created_at: datetime | None = Query(
        default=None,
        description="Return the page before this message timestamp; pair with before_message_id.",
    ),
    before_message_id: str | None = Query(
        default=None,
        min_length=1,
        max_length=64,
        description="Tie-breaker message ID for stable cursor pagination.",
    ),
    user: User = Depends(require_roles("patient", "doctor")),
) -> list[ChatMessageResponse]:
    if (before_created_at is None) != (before_message_id is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="before_created_at and before_message_id must be provided together.",
        )
    try:
        return ChatService.list_messages(
            user,
            connection_id,
            limit=limit,
            before_created_at=before_created_at,
            before_message_id=before_message_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/connections/{connection_id}/messages",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["chat"],
)
async def send_message(
    connection_id: str,
    payload: ChatMessageCreate,
    user: User = Depends(require_roles("patient", "doctor")),
) -> ChatMessageResponse:
    try:
        await run_in_threadpool(
            enforce_user_rate_limit,
            user.id,
            scope="chat.message_send",
            max_requests=settings.chat_send_user_rate_limit,
            window_seconds=settings.chat_send_user_rate_window_seconds,
        )
        message = await run_in_threadpool(
            ChatService.send_message, user, connection_id, payload.body, payload.attachment_document_id
        )
        # Include only the normal message response; subscribers are authorized
        # participants on this accepted connection.
        await chat_realtime.publish(connection_id, message.model_dump(mode="json"))
        return message
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/connections/{connection_id}/documents", response_model=list[ChatAttachmentOption], tags=["chat"])
def list_chat_documents(
    connection_id: str,
    user: User = Depends(require_roles("patient", "doctor")),
) -> list[ChatAttachmentOption]:
    enforce_user_rate_limit(
        user.id, scope="chat.attachments_list",
        max_requests=settings.chat_send_user_rate_limit,
        window_seconds=settings.chat_send_user_rate_window_seconds,
    )
    try:
        return ChatService.list_attachable_documents(user, connection_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/connections/{connection_id}/messages/read", response_model=ChatReadResponse, tags=["chat"])
def mark_messages_read(
    connection_id: str,
    user: User = Depends(require_roles("patient", "doctor")),
) -> ChatReadResponse:
    enforce_user_rate_limit(
        user.id, scope="chat.messages_read",
        max_requests=settings.chat_send_user_rate_limit,
        window_seconds=settings.chat_send_user_rate_window_seconds,
    )
    try:
        return ChatReadResponse(updated_count=ChatService.mark_read(user, connection_id))
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/connections/{connection_id}/audio-messages",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["chat"],
)
async def send_connection_audio_message(
    connection_id: str,
    file: UploadFile = File(...),
    duration_seconds: int | None = Form(default=None),
    user: User = Depends(require_roles("patient", "doctor")),
) -> ChatMessageResponse:
    """Upload and send an audio voice message inside an accepted care connection."""
    enforce_user_rate_limit(
        user.id,
        scope="chat.send",
        max_requests=settings.chat_send_user_rate_limit,
        window_seconds=settings.chat_send_user_rate_window_seconds,
    )
    try:
        content = file.file.read(MAX_AUDIO_MESSAGE_BYTES + 1)
        message = ChatService.send_audio_message(
            user,
            connection_id,
            content=content,
            content_type=file.content_type,
            duration_seconds=duration_seconds,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    finally:
        file.file.close()

    await chat_realtime.publish(
        connection_id, message.model_dump(mode="json")
    )
    return message


@router.get("/connections/{connection_id}/audio-messages/{message_id}", tags=["chat"])
def download_connection_audio_message(
    connection_id: str,
    message_id: str,
    user: User = Depends(require_roles("patient", "doctor")),
) -> Response:
    """Stream an audio voice message for an authorized connection participant."""
    try:
        audio_bytes, media_type = ChatService.get_audio_message(
            user, connection_id, message_id
        )
        return Response(content=audio_bytes, media_type=media_type)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/connections/{connection_id}/audio-messages/{message_id}/transcript",
    tags=["chat", "clinical ai"],
)
async def transcribe_connection_audio_message(
    connection_id: str,
    message_id: str,
    user: User = Depends(require_roles("doctor")),
) -> dict[str, str]:
    """Transcribe a selected voice note for clinician review."""
    if not settings.audio_transcription_enabled or not settings.audio_transcription_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Audio transcription is not configured for this environment.",
        )
    await run_in_threadpool(
        enforce_user_rate_limit,
        user.id,
        scope="chat.audio_transcription",
        max_requests=settings.audio_transcription_user_rate_limit,
        window_seconds=settings.audio_transcription_user_rate_window_seconds,
    )
    try:
        audio_bytes, media_type = await run_in_threadpool(
            ChatService.get_audio_message, user, connection_id, message_id
        )
        await run_in_threadpool(
            ChatService.audit_audio_transcription_request,
            user,
            connection_id,
            message_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    extension = {
        "audio/mp4": "m4a",
        "audio/m4a": "m4a",
        "audio/x-m4a": "m4a",
        "audio/mpeg": "mp3",
        "audio/mp3": "mp3",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "audio/aac": "aac",
        "audio/ogg": "ogg",
        "audio/webm": "webm",
    }.get(media_type, "m4a")
    try:
        transcript = await transcribe_audio(
            content=audio_bytes,
            filename=f"care-voice-note.{extension}",
            content_type=media_type,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except Exception as exc:
        # Do not expose provider response bodies, request metadata, or credentials.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The transcription provider could not process this voice message.",
        ) from exc
    return {"transcript": transcript}
