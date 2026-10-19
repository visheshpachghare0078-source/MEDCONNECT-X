"""Domain errors translated into HTTP responses by API routes."""


class ResourceNotFoundError(Exception):
    """Raised when a requested record is missing or outside the caller's scope."""


class ConflictError(Exception):
    """Raised when a requested state transition is not currently allowed."""


class VideoCallUnavailableError(Exception):
    """Raised when a video session cannot be issued or joined."""


class VideoProviderError(Exception):
    """Raised when the external video provider cannot create a session."""
