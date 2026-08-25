"""Core HTTP client shared by every resource.

Every AlicerceLabs API answers with the same envelope on success —
``{"success": true, "data": ..., "meta": {...}}`` — except QRCode, Imagem's
``/transform``, Templating, and Functions' ``/invoke``, which answer with
raw bytes (an image, a PDF, or whatever the client's own function
returned). ``request()`` handles the JSON case; ``request_raw()`` handles
the raw-bytes case. Both raise the same typed exceptions on error, since
errors are *always* the JSON envelope, even for raw-bytes endpoints.
"""

from __future__ import annotations

from typing import Any, Mapping

import requests

from ._exceptions import AlicerceLabsError, _error_for_status

DEFAULT_API_BASE = "https://api.alicercelabs.com.br"
DEFAULT_ACCOUNT_BASE = "https://app.alicercelabs.com.br"


class BinaryResponse:
    """What a raw-bytes endpoint (QRCode, Imagem transform, Templating,
    Functions invoke) returns. ``status_code`` and ``headers`` matter
    mainly for Functions' ``invoke`` — its status/headers are whatever the
    client's own function set, not a fixed content type like the others.
    ``headers`` is case-insensitive on lookup (``headers["x-request-id"]``
    and ``headers["X-Request-Id"]`` are the same key), matching how HTTP
    headers actually work: the server can send any casing it wants.
    """

    __slots__ = ("content", "content_type", "status_code", "headers")

    def __init__(self, content: bytes, content_type: str, status_code: int, headers: Mapping[str, str]) -> None:
        self.content = content
        self.content_type = content_type
        self.status_code = status_code
        self.headers = headers

    def save(self, path: str) -> None:
        """Write the bytes to a file — the common thing you want to do
        with a generated image or PDF."""
        with open(path, "wb") as f:
            f.write(self.content)

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return f"BinaryResponse(content_type={self.content_type!r}, {len(self.content)} bytes)"


class BaseClient:
    """Shared request machinery. Not instantiated directly — see
    ``alicercelabs.AlicerceLabs``.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        api_base: str = DEFAULT_API_BASE,
        account_base: str = DEFAULT_ACCOUNT_BASE,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.account_base = account_base.rstrip("/")
        self.timeout = timeout
        self._session = session or requests.Session()

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if extra:
            headers.update(extra)
        return headers

    def _raise_for_error(self, resp: requests.Response) -> None:
        if resp.ok:
            return
        message = f"unexpected response (status {resp.status_code})"
        try:
            body = resp.json()
            if isinstance(body, dict) and body.get("error"):
                message = body["error"]
        except ValueError:
            pass
        request_id = None
        try:
            request_id = resp.json().get("meta", {}).get("request_id")
        except Exception:
            pass
        error_cls = _error_for_status(resp.status_code)
        kwargs: dict[str, Any] = {"status_code": resp.status_code, "request_id": request_id}
        if resp.status_code == 429 and "Retry-After" in resp.headers:
            try:
                kwargs["retry_after"] = int(resp.headers["Retry-After"])
            except ValueError:
                pass
        raise error_cls(message, **kwargs)

    def request(
        self,
        method: str,
        path: str,
        *,
        base: str | None = None,
        params: dict[str, Any] | None = None,
        json: Any = None,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Calls a JSON-envelope endpoint and returns ``data`` already
        unwrapped from ``{"success": true, "data": ...}``."""
        url = (base or self.api_base) + path
        resp = self._session.request(
            method,
            url,
            params=_clean(params),
            json=json,
            data=data,
            headers=self._headers(headers),
            timeout=self.timeout,
        )
        self._raise_for_error(resp)
        if resp.status_code == 204 or not resp.content:
            return None
        body = resp.json()
        return body.get("data")

    def request_raw(
        self,
        method: str,
        path: str,
        *,
        base: str | None = None,
        params: dict[str, Any] | None = None,
        json: Any = None,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> BinaryResponse:
        """Calls one of the raw-bytes endpoints. Errors from these still
        come back as the normal JSON envelope, so error handling is
        unchanged — only the success path is bytes instead of JSON."""
        url = (base or self.api_base) + path
        resp = self._session.request(
            method,
            url,
            params=_clean(params),
            json=json,
            data=data,
            headers=self._headers(headers),
            timeout=self.timeout,
        )
        self._raise_for_error(resp)
        return BinaryResponse(
            content=resp.content,
            content_type=resp.headers.get("Content-Type", "application/octet-stream"),
            status_code=resp.status_code,
            headers=resp.headers,  # requests.Response.headers is already case-insensitive
        )


def _clean(params: dict[str, Any] | None) -> dict[str, Any] | None:
    """Drops ``None`` values so callers can pass every optional kwarg
    through unconditionally without every endpoint re-implementing that
    filter."""
    if not params:
        return None
    return {k: v for k, v in params.items() if v is not None}
