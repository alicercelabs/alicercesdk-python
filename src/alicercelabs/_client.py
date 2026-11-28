"""Core HTTP client shared by every resource.

Every AlicerceLabs API answers with the same envelope on success,
``{"success": true, "data": ..., "meta": {...}}``, except QRCode, Imagem's
``/transform``, Templating, Functions' ``/invoke`` and ``/ip/self/ip``,
which answer with raw bytes (an image, a PDF, plain text, or whatever the
client's own function returned). ``request()`` handles the JSON case;
``request_raw()`` handles the raw-bytes case. Both raise the same typed
exceptions on error, since errors are *always* the JSON envelope, even for
raw-bytes endpoints.
"""

from __future__ import annotations

import email.utils
import platform
import random
import time
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

import requests

from ._exceptions import (
    AlicerceLabsError,
    APIConnectionError,
    APITimeoutError,
    _error_for_status,
)
from ._version import __version__

DEFAULT_API_BASE = "https://api.alicercelabs.com.br"
DEFAULT_ACCOUNT_BASE = "https://app.alicercelabs.com.br"

_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
_RETRYABLE_STATUS = frozenset({502, 503, 504})


def _seg(value: Any) -> str:
    """Escapes one path segment, so a KV key like ``"a?b"`` or
    ``"cache#1"`` reaches the server as that key instead of turning into a
    query string or fragment of some other URL."""
    return quote(str(value), safe="")


def _parse_retry_after(value: str | None) -> int | None:
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return int(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    return max(0, int(when.timestamp() - time.time()))


class BinaryResponse:
    """What a raw-bytes endpoint (QRCode, Imagem transform, Templating,
    Functions invoke) returns. ``status_code`` and ``headers`` matter
    mainly for Functions' ``invoke``: its status/headers are whatever the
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
        """Write the bytes to a file, the common thing you want to do
        with a generated image or PDF."""
        with open(path, "wb") as f:
            f.write(self.content)

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return f"BinaryResponse(content_type={self.content_type!r}, {len(self.content)} bytes)"


class BaseClient:
    """Shared request machinery. Not instantiated directly, see
    ``alicercelabs.AlicerceLabs``.
    """

    _retry_base_delay = 0.5

    def __init__(
        self,
        api_key: str | None = None,
        *,
        api_base: str = DEFAULT_API_BASE,
        account_base: str = DEFAULT_ACCOUNT_BASE,
        timeout: float = 30.0,
        session: requests.Session | None = None,
        max_retries: int = 2,
        max_retry_wait: float = 5.0,
        user_agent: str | None = None,
    ) -> None:
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.account_base = account_base.rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.max_retry_wait = max_retry_wait
        self._session = session or requests.Session()
        ua = f"alicercelabs-python/{__version__} (python/{platform.python_version()}; {platform.system().lower() or 'unknown'})"
        self.user_agent = f"{ua} {user_agent}" if user_agent else ua

    def __repr__(self) -> str:
        return f"{type(self).__name__}(api_base={self.api_base!r}, api_key={'***' if self.api_key else None})"

    def _headers(self, extra: dict[str, str] | None = None, *, authenticate: bool = True) -> dict[str, str]:
        headers = {"User-Agent": self.user_agent}
        if authenticate and self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if extra:
            headers.update(extra)
        return headers

    def _backoff(self, attempt: int) -> float:
        delay = min(self.max_retry_wait, self._retry_base_delay * (2**attempt))
        return delay * random.uniform(0.5, 1.0)

    def _send(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        auth: Any = None,
    ) -> requests.Response:
        """One logical call, with retries. Connection errors and 502/503/504
        are retried only for idempotent methods (GET/PUT/DELETE), since a
        POST may already have been applied. 429 is retried for any method,
        because the server rejects it before doing any work. A
        ``Retry-After`` longer than ``max_retry_wait`` is never waited out:
        the error is raised right away with ``retry_after`` set."""
        method = method.upper()
        idempotent = method in _IDEMPOTENT_METHODS
        attempt = 0
        while True:
            try:
                resp = self._session.request(
                    method,
                    url,
                    params=_clean(params),
                    json=json,
                    data=data,
                    headers=self._headers(headers, authenticate=auth is None),
                    auth=auth,
                    timeout=self.timeout,
                )
            except requests.Timeout as exc:
                if idempotent and attempt < self.max_retries:
                    time.sleep(self._backoff(attempt))
                    attempt += 1
                    continue
                raise APITimeoutError(f"request timed out after {self.timeout}s: {method} {url}") from exc
            except requests.RequestException as exc:
                if idempotent and attempt < self.max_retries:
                    time.sleep(self._backoff(attempt))
                    attempt += 1
                    continue
                raise APIConnectionError(f"connection failed: {method} {url}: {exc}") from exc

            if attempt < self.max_retries and (
                resp.status_code == 429 or (idempotent and resp.status_code in _RETRYABLE_STATUS)
            ):
                retry_after = _parse_retry_after(resp.headers.get("Retry-After"))
                if retry_after is None and resp.status_code == 429:
                    return resp
                delay = float(retry_after) if retry_after is not None else self._backoff(attempt)
                if delay <= self.max_retry_wait:
                    resp.close()
                    time.sleep(delay)
                    attempt += 1
                    continue
            return resp

    def _raise_for_error(self, resp: requests.Response) -> None:
        if resp.ok:
            return
        message = f"unexpected response (status {resp.status_code})"
        request_id = None
        try:
            body = resp.json()
        except ValueError:
            body = None
        if isinstance(body, dict):
            if body.get("error"):
                message = body["error"]
            meta = body.get("meta")
            if isinstance(meta, dict):
                request_id = meta.get("request_id")
        error_cls = _error_for_status(resp.status_code)
        raise error_cls(
            message,
            status_code=resp.status_code,
            request_id=request_id,
            retry_after=_parse_retry_after(resp.headers.get("Retry-After")),
        )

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
        auth: Any = None,
    ) -> Any:
        """Calls a JSON-envelope endpoint and returns ``data`` already
        unwrapped from ``{"success": true, "data": ...}``."""
        resp = self._send(
            method, (base or self.api_base) + path, params=params, json=json, data=data, headers=headers, auth=auth
        )
        self._raise_for_error(resp)
        if resp.status_code == 204 or not resp.content:
            return None
        try:
            body = resp.json()
        except ValueError as exc:
            raise AlicerceLabsError(
                f"response is not valid JSON (status {resp.status_code})", status_code=resp.status_code
            ) from exc
        if not isinstance(body, dict):
            raise AlicerceLabsError(
                f"response is not the expected JSON envelope (status {resp.status_code})",
                status_code=resp.status_code,
            )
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
        unchanged: only the success path is bytes instead of JSON."""
        resp = self._send(method, (base or self.api_base) + path, params=params, json=json, data=data, headers=headers)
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
