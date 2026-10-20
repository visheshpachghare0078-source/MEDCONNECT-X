"""Fail-closed ClamAV INSTREAM integration for medical-document uploads."""

from __future__ import annotations

import socket
import struct

from app.core.config import settings
from app.services.errors import (
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentScanUnavailableError,
)


_CHUNK_BYTES = 64 * 1024
_MAX_REPLY_BYTES = 4096


class MedicalDocumentScanner:
    """Stream in-memory document bytes to a private ClamAV daemon."""

    @staticmethod
    def is_available() -> bool:
        """Ping ClamAV without sending or retaining document data."""
        host = settings.medical_document_scanner_host
        if not settings.medical_document_scanner_configured or host is None:
            return False
        timeout_seconds = min(2, settings.medical_document_scanner_timeout_seconds)
        try:
            with socket.create_connection(
                (host, settings.medical_document_scanner_port),
                timeout=timeout_seconds,
            ) as connection:
                connection.settimeout(timeout_seconds)
                connection.sendall(b"zPING\0")
                return MedicalDocumentScanner._read_reply(connection) == b"PONG"
        except (MedicalDocumentScanUnavailableError, OSError, TimeoutError):
            return False

    @staticmethod
    def scan(content: bytes) -> None:
        host = settings.medical_document_scanner_host
        if not settings.medical_document_scanner_configured or host is None:
            raise MedicalDocumentScanUnavailableError("Document malware scanning is not configured.")

        try:
            with socket.create_connection(
                (host, settings.medical_document_scanner_port),
                timeout=settings.medical_document_scanner_timeout_seconds,
            ) as connection:
                connection.settimeout(settings.medical_document_scanner_timeout_seconds)
                connection.sendall(b"zINSTREAM\0")
                for offset in range(0, len(content), _CHUNK_BYTES):
                    chunk = content[offset : offset + _CHUNK_BYTES]
                    connection.sendall(struct.pack(">I", len(chunk)))
                    connection.sendall(chunk)
                connection.sendall(struct.pack(">I", 0))
                reply = MedicalDocumentScanner._read_reply(connection)
        except MedicalDocumentScanUnavailableError:
            raise
        except (OSError, TimeoutError, struct.error) as exc:
            raise MedicalDocumentScanUnavailableError("Document malware scanning is unavailable.") from exc

        normalized_reply = reply.decode("utf-8", errors="replace").strip()
        if normalized_reply.endswith(": OK"):
            return
        if normalized_reply.endswith(" FOUND"):
            raise MedicalDocumentMalwareDetectedError("The uploaded document was rejected by malware scanning.")
        raise MedicalDocumentScanUnavailableError("Document malware scanning did not return a clean result.")

    @staticmethod
    def _read_reply(connection: socket.socket) -> bytes:
        reply = bytearray()
        while len(reply) < _MAX_REPLY_BYTES:
            chunk = connection.recv(min(1024, _MAX_REPLY_BYTES - len(reply)))
            if not chunk:
                break
            terminator = chunk.find(b"\0")
            if terminator >= 0:
                reply.extend(chunk[:terminator])
                return bytes(reply)
            reply.extend(chunk)
        if reply:
            raise MedicalDocumentScanUnavailableError("Document malware scanning returned an invalid response.")
        raise MedicalDocumentScanUnavailableError("Document malware scanning returned no result.")
