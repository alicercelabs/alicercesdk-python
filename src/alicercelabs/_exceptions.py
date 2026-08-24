"""Exceptions raised by the AlicerceLabs client.

Every non-2xx response from the API raises ``AlicerceLabsError`` (or one of
its subclasses below, chosen by HTTP status). The exception always carries
the parsed ``error`` message from the API's own JSON envelope
(``{"success": false, "error": "..."}"``) when the response was JSON — for
the handful of endpoints that answer with raw bytes on success (QRCode,
Imagem, Templating, Functions invoke), errors still come back as the normal
JSON envelope, so this covers every endpoint.
"""

from __future__ import annotations


class AlicerceLabsError(Exception):
    """Base class for every error this SDK raises for a failed API call."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        request_id: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.request_id = request_id

    def __str__(self) -> str:  # pragma: no cover - trivial
        if self.status_code:
            return f"[{self.status_code}] {self.message}"
        return self.message


class AuthenticationError(AlicerceLabsError):
    """401 — missing or invalid token/API key."""


class NotFoundError(AlicerceLabsError):
    """404 — the thing you asked for doesn't exist."""


class ValidationError(AlicerceLabsError):
    """400 — the request itself was malformed (bad params, bad body)."""


class RateLimitError(AlicerceLabsError):
    """429 — quota exceeded. ``retry_after`` is seconds, from the
    ``Retry-After`` response header, when the server sent one."""

    def __init__(self, *args, retry_after: int | None = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.retry_after = retry_after


class ServiceUnavailableError(AlicerceLabsError):
    """503 — an optional dependency for this endpoint isn't configured, or
    is temporarily down. Not every AlicerceLabs deployment enables every
    API; this is how you find out one is off."""


class ServerError(AlicerceLabsError):
    """Any other 5xx."""


def _error_for_status(status_code: int) -> type[AlicerceLabsError]:
    if status_code == 400:
        return ValidationError
    if status_code == 401:
        return AuthenticationError
    if status_code == 404:
        return NotFoundError
    if status_code == 429:
        return RateLimitError
    if status_code == 503:
        return ServiceUnavailableError
    if status_code >= 500:
        return ServerError
    return AlicerceLabsError
