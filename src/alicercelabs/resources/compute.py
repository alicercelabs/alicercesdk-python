"""Functions: upload a WASM binary, invoke it over HTTP or schedule it
with ``client.cron``. See https://alicercelabs.com.br/apis/functions for
the sandbox's exact guarantees (no network, no filesystem, bounded
memory/time/output) and the stdin/stdout JSON envelope a function itself
needs to speak.
"""

from __future__ import annotations

from typing import Any

from .._client import BinaryResponse, _seg


class Functions:
    def __init__(self, client) -> None:
        self._client = client

    def list(self) -> list[dict[str, Any]]:
        return self._client.request("GET", "/api/v1/functions")["functions"] or []

    def get(self, name: str) -> dict[str, Any]:
        return self._client.request("GET", f"/api/v1/functions/{_seg(name)}")

    def deploy(self, name: str, wasm: bytes) -> dict[str, Any]:
        """Uploads (or replaces) a compiled WASM binary. Any language that
        compiles to WASI works, including plain Go (``GOOS=wasip1
        GOARCH=wasm go build``). The same name is what ``client.cron``
        jobs use as ``image_source``."""
        return self._client.request("PUT", f"/api/v1/functions/{_seg(name)}", data=wasm)

    def delete(self, name: str) -> None:
        self._client.request("DELETE", f"/api/v1/functions/{_seg(name)}")

    def invoke(self, name: str, body: bytes | str = b"") -> BinaryResponse:
        """Runs a deployed function. The response is exactly what the
        function itself produced (status, headers, body), not the usual
        envelope, since it's the client's own code's output.

        Raises ``ServerError`` (500) when the function exits non-zero,
        writes something that isn't a valid envelope or writes more than
        1 MB to stdout (the run is aborted right there), and
        ``ServerError`` with status 504 when it times out."""
        if isinstance(body, str):
            body = body.encode("utf-8")
        return self._client.request_raw("POST", f"/api/v1/functions/{_seg(name)}/invoke", data=body)
