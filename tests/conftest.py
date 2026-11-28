"""A tiny real HTTP server (not a mocked transport) that the tests point
the SDK at — same "test against something real" discipline the rest of
AlicerceLabs is built with. ``routes`` maps ``"METHOD path"`` to a
``(status, body_bytes, content_type)`` tuple, or a 4-tuple with an extra
``{header: value}`` dict as the last element when a test needs to check a
custom response header. A route can also be a list of those tuples, served
in order, one per request, with the last one repeating (for retry and
pagination tests). Anything not registered answers 404 with the standard
error envelope. ``requests`` lists every request the server saw.
"""

from __future__ import annotations

import http.server
import json
import threading
from http.server import BaseHTTPRequestHandler

import pytest


class _Handler(BaseHTTPRequestHandler):
    routes: dict = {}
    last_request: dict | None = None
    requests: list = []

    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b""
        _Handler.last_request = {
            "method": self.command,
            "path": self.path,
            "headers": dict(self.headers),
            "body": body,
        }
        _Handler.requests.append(_Handler.last_request)
        key = f"{self.command} {self.path.split('?')[0]}"
        extra_headers: dict[str, str] = {}
        if key not in self.routes:
            status, payload, ctype = 404, json.dumps({"success": False, "error": "not found"}).encode(), "application/json"
        else:
            route = self.routes[key]
            if isinstance(route, list):
                route = route.pop(0) if len(route) > 1 else route[0]
            status, payload, ctype = route[:3]
            if len(route) > 3:
                extra_headers = route[3]
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        if status == 429 and "Retry-After" not in extra_headers:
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
    _Handler.requests = []
    httpd = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    yield _Handler, f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def envelope(data=None, *, request_id="req_test") -> bytes:
    return json.dumps({"success": True, "data": data, "meta": {"request_id": request_id}}).encode()


def error_envelope(message: str) -> bytes:
    return json.dumps({"success": False, "error": message}).encode()
