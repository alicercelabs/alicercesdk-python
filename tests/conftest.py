"""A tiny real HTTP server (not a mocked transport) that the tests point
the SDK at — same "test against something real" discipline the rest of
AlicerceLabs is built with. ``routes`` maps ``"METHOD path"`` to a
``(status, body_bytes, content_type)`` tuple, or a 4-tuple with an extra
``{header: value}`` dict as the last element when a test needs to check a
custom response header; anything not registered answers 404 with the
standard error envelope.
"""

from __future__ import annotations

import http.server
import json
import threading
from http.server import BaseHTTPRequestHandler

import pytest


class _Handler(BaseHTTPRequestHandler):
    routes: dict[str, tuple[int, bytes, str]] = {}
    last_request: dict | None = None

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b""
        _Handler.last_request = {
            "method": self.command,
            "path": self.path,
            "headers": dict(self.headers),
            "body": body,
        }
        key = f"{self.command} {self.path.split('?')[0]}"
        extra_headers: dict[str, str] = {}
        if key not in self.routes:
            status, payload, ctype = 404, json.dumps({"success": False, "error": "not found"}).encode(), "application/json"
        else:
            route = self.routes[key]
            status, payload, ctype = route[:3]
            if len(route) > 3:
                extra_headers = route[3]
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        if status == 429:
            self.send_header("Retry-After", "60")
        for name, value in extra_headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(payload)

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_DELETE = _handle

    def log_message(self, *args):  # silence the default stderr logging
        pass


@pytest.fixture
def server():
    _Handler.routes = {}
    _Handler.last_request = None
    httpd = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield _Handler, f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def envelope(data=None, *, request_id="req_test") -> bytes:
    return json.dumps({"success": True, "data": data, "meta": {"request_id": request_id}}).encode()


def error_envelope(message: str) -> bytes:
    return json.dumps({"success": False, "error": message}).encode()
