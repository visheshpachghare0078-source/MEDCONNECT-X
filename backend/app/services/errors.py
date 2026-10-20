"""Domain errors translated into HTTP responses by API routes."""


class ResourceNotFoundError(Exception):
    """Raised when a requested record is missing or outside the caller's scope."""


class ConflictError(Exception):
    """Raised when a requested state transition is not currently allowed."""


class VideoCallUnavailableError(Exception):
    """Raised when a video session cannot be issued or joined."""


class VideoProviderError(Exception):
    """Raised when the external video provider cannot create a session."""


class InvalidMedicalDocumentError(Exception):
    """Raised when an uploaded medical document has an unsupported format."""


class MedicalDocumentTooLargeError(Exception):
    """Raised when a medical document exceeds the configured size limit."""


class MedicalDocumentStorageError(Exception):
    """Raised when private medical-document storage is unavailable."""


class MedicalDocumentScanUnavailableError(MedicalDocumentStorageError):
    """Raised when a document cannot be scanned before storage."""


class MedicalDocumentMalwareDetectedError(Exception):
    """Raised when the malware scanner rejects an uploaded document."""


class MedicalDocumentPurgeIncompleteError(MedicalDocumentStorageError):
    """Raised when a bounded cleanup leaves failed storage objects for retry."""
