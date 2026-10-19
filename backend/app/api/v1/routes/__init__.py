"""Version 1 API routes."""

from .auth import router as auth_router
from .appointments import router as appointments_router
from .connections import router as connections_router
from .doctors import router as doctors_router
from .notifications import router as notifications_router
from .profile import router as profile_router
from .system import router as system_router

__all__ = [
    "auth_router",
    "appointments_router",
    "connections_router",
    "doctors_router",
    "notifications_router",
    "profile_router",
    "system_router",
]
