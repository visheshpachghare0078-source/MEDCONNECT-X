"""Authenticated endpoints for mobile push notification registration."""

from fastapi import APIRouter, Depends

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.notifications import DeviceTokenRequest, DeviceTokenResponse
from app.services.notification_service import NotificationService

router = APIRouter()


@router.put(
    "/notifications/device-token",
    response_model=DeviceTokenResponse,
    tags=["notifications"],
)
def register_device_token(
    payload: DeviceTokenRequest,
    user: User = Depends(require_roles("patient", "doctor")),
) -> DeviceTokenResponse:
    NotificationService.register_device(user, payload.token)
    return DeviceTokenResponse(registered=True)


@router.delete(
    "/notifications/device-token",
    response_model=DeviceTokenResponse,
    tags=["notifications"],
)
def remove_device_token(
    payload: DeviceTokenRequest,
    user: User = Depends(require_roles("patient", "doctor")),
) -> DeviceTokenResponse:
    NotificationService.remove_device(user, payload.token)
    return DeviceTokenResponse(removed=True)
