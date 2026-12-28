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


class InvalidXrayImageError(Exception):
    """Raised when an uploaded chest X-ray is not processable."""


class XrayModelUnavailableError(Exception):
    """Raised when the configured pretrained screening model cannot be loaded."""


class XrayScreeningDisabledError(Exception):
    """Raised when the research-only screening feature is disabled."""


class InvalidCtVolumeError(Exception):
    """Raised when an uploaded CT volume or slice is not processable."""


class CtModelUnavailableError(Exception):
    """Raised when MONAI or the configured pretrained CT bundle cannot be loaded."""


class CtScreeningDisabledError(Exception):
    """Raised when the research-only CT screening feature is disabled."""
