"""Small authenticated HTTP bridge from a temporary tunnel to private clamd TCP."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import os
import socket
import struct


TOKEN = os.environ.get("MEDICAL_DOCUMENT_SCANNER_GATEWAY_TOKEN", "")
MAX_BYTES = int(os.environ.get("MEDICAL_DOCUMENT_SCANNER_MAX_BYTES", str(20 * 1024 * 1024)))
CLAMAV_HOST = os.environ.get("MEDICAL_DOCUMENT_SCANNER_HOST", "clamav")
CLAMAV_PORT = int(os.environ.get("MEDICAL_DOCUMENT_SCANNER_PORT", "3310"))
CLAMAV_TIMEOUT = 30
CHUNK_BYTES = 64 * 1024


def read_clamd_reply(connection: socket.socket) -> bytes:
    reply = bytearray()
    while len(reply) < 4096:
        chunk = connection.recv(min(1024, 4096 - len(reply)))
        if not chunk:
            break
        terminator = chunk.find(b"\0")
        if terminator >= 0:
            reply.extend(chunk[:terminator])
            return bytes(reply)
        reply.extend(chunk)
    raise RuntimeError("Invalid response from scanner")


def scan_with_clamd(content: bytes) -> str:
    with socket.create_connection((CLAMAV_HOST, CLAMAV_PORT), timeout=CLAMAV_TIMEOUT) as connection:
        connection.settimeout(CLAMAV_TIMEOUT)
        connection.sendall(b"zINSTREAM\0")
        for offset in range(0, len(content), CHUNK_BYTES):
            chunk = content[offset : offset + CHUNK_BYTES]
            connection.sendall(struct.pack(">I", len(chunk)))
            connection.sendall(chunk)
        connection.sendall(struct.pack(">I", 0))
        reply = read_clamd_reply(connection).decode("utf-8", errors="replace").strip()
    if reply.endswith(": OK"):
        return "clean"
    if reply.endswith(" FOUND"):
        return "infected"
    raise RuntimeError("Scanner did not return a clean result")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, _format: str, *_args: object) -> None:
        # Do not log request metadata or document-related details.
        return

    def _authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        expected = f"Bearer {TOKEN}"
        valid = bool(TOKEN) and hmac.compare_digest(supplied.encode(), expected.encode())
        if not valid:
            self.send_response(401)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
        return valid

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if not self._authorized():
            return
        if self.path != "/health":
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        try:
            with socket.create_connection((CLAMAV_HOST, CLAMAV_PORT), timeout=2) as connection:
                connection.settimeout(2)
                connection.sendall(b"zPING\0")
                if read_clamd_reply(connection) != b"PONG":
                    raise RuntimeError("Scanner health check failed")
        except (OSError, RuntimeError, TimeoutError):
            self.send_response(503)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if not self._authorized():
            return
        if self.path != "/scan" or self.headers.get_content_type() != "application/octet-stream":
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BYTES:
            self.send_response(413 if length > MAX_BYTES else 400)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            return
        content = self.rfile.read(length)
        if len(content) != length:
            self.send_response(400)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            return
        try:
            result = scan_with_clamd(content)
        except (OSError, RuntimeError, TimeoutError, struct.error):
            self.send_response(503)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(422 if result == "infected" else 204)
        self.send_header("Content-Length", "0")
        self.end_headers()


if __name__ == "__main__":
    if len(TOKEN) < 32:
        raise SystemExit("MEDICAL_DOCUMENT_SCANNER_GATEWAY_TOKEN must be at least 32 characters.")
    if not 1 <= MAX_BYTES <= 20 * 1024 * 1024:
        raise SystemExit("MEDICAL_DOCUMENT_SCANNER_MAX_BYTES must be between 1 and 20 MiB.")
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
