"""Functions — upload a WASM binary, invoke it over HTTP. See
https://alicercelabs.com.br/apis/functions for the sandbox's exact
guarantees (no network, no filesystem, bounded memory/time) and the
stdin/stdout JSON envelope a function itself needs to speak.
"""

from __future__ import annotations

from typing import Any

from .._client import BinaryResponse


class Functions:
    def __init__(self, client) -> None:
        self._client = client

    def list(self) -> list[dict[str, Any]]:
        return self._client.request("GET", "/api/v1/functions")["functions"]

    def get(self, name: str) -> dict[str, Any]:
        return self._client.request("GET", f"/api/v1/functions/{name}")

    def deploy(self, name: str, wasm: bytes) -> dict[str, Any]:
        """Uploads a compiled WASM binary — any language that compiles to
        WASI works, including plain Go (``GOOS=wasip1 GOARCH=wasm go
        build``)."""
        return self._client.request("PUT", f"/api/v1/functions/{name}", data=wasm)

    def delete(self, name: str) -> None:
        self._client.request("DELETE", f"/api/v1/functions/{name}")

    def invoke(self, name: str, body: bytes | str = b"") -> BinaryResponse:
        """Runs a deployed function. The response is exactly what the
        function itself produced (status, headers, body) — not the usual
        envelope, since it's the client's own code's output, not ours."""
        if isinstance(body, str):
            body = body.encode("utf-8")
        return self._client.request_raw("POST", f"/api/v1/functions/{name}/invoke", data=body)
