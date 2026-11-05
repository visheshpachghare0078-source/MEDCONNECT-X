"""Fail-closed ClamAV INSTREAM integration for medical-document uploads."""

from __future__ import annotations

import socket
import struct
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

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
        if settings.medical_document_scanner_url:
            return MedicalDocumentScanner._http_is_available()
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
        if settings.medical_document_scanner_url:
            MedicalDocumentScanner._http_scan(content)
            return
        host = settings.medical_document_scanner_host
        if not settings.medical_document_scanner_configured or host is None:
            raise MedicalDocumentScanUnavailableError(
                "Document malware scanning is not configured."
            )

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
            raise MedicalDocumentScanUnavailableError(
                "Document malware scanning is unavailable."
            ) from exc

        normalized_reply = reply.decode("utf-8", errors="replace").strip()
        if normalized_reply.endswith(": OK"):
            return
        if normalized_reply.endswith(" FOUND"):
            raise MedicalDocumentMalwareDetectedError(
                "The uploaded document was rejected by malware scanning."
            )
        raise MedicalDocumentScanUnavailableError(
            "Document malware scanning did not return a clean result."
        )

    @staticmethod
    def _http_request(path: str, content: bytes | None = None) -> int:
        base_url = (settings.medical_document_scanner_url or "").rstrip("/")
        token = settings.medical_document_scanner_token
        if not base_url or not token:
            raise MedicalDocumentScanUnavailableError(
                "Document malware scanning is not configured."
            )
        request = Request(
            f"{base_url}{path}",
            data=content,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/octet-stream",
            }
            if content is not None
            else {"Authorization": f"Bearer {token}"},
            method="POST" if content is not None else "GET",
        )
        try:
            with urlopen(
                request, timeout=settings.medical_document_scanner_timeout_seconds
            ) as response:
                return response.status
        except HTTPError as exc:
            return exc.code
        except (URLError, OSError, TimeoutError) as exc:
            raise MedicalDocumentScanUnavailableError(
                "Document malware scanning is unavailable."
            ) from exc

    @staticmethod
    def _http_is_available() -> bool:
        try:
            return MedicalDocumentScanner._http_request("/health") == 204
        except MedicalDocumentScanUnavailableError:
            return False

    @staticmethod
    def _http_scan(content: bytes) -> None:
        try:
            status = MedicalDocumentScanner._http_request("/scan", content)
        except MedicalDocumentScanUnavailableError:
            raise
        if status == 204:
            return
        if status == 422:
            raise MedicalDocumentMalwareDetectedError(
                "The uploaded document was rejected by malware scanning."
            )
        raise MedicalDocumentScanUnavailableError(
            "Document malware scanning did not return a clean result."
        )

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
            raise MedicalDocumentScanUnavailableError(
                "Document malware scanning returned an invalid response."
            )
        raise MedicalDocumentScanUnavailableError("Document malware scanning returned no result.")
