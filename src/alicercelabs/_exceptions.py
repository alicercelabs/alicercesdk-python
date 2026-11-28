"""Exceptions raised by the AlicerceLabs client.

Every non-2xx response from the API raises ``AlicerceLabsError`` (or one of
its subclasses below, chosen by HTTP status). The exception always carries
the parsed ``error`` message from the API's own JSON envelope
(``{"success": false, "error": "..."}"``) when the response was JSON. The
handful of endpoints that answer with raw bytes on success (QRCode, Imagem,
Templating, Functions invoke) still send errors as the normal JSON
envelope, so this covers every endpoint.

A request that never got an HTTP response at all (DNS failure, connection
refused, timeout) raises ``APIConnectionError``/``APITimeoutError``, which
also inherit from ``AlicerceLabsError``, so a single
``except AlicerceLabsError`` catches every failure the SDK can produce.
"""

from __future__ import annotations


class AlicerceLabsError(Exception):
    """Base class for every error this SDK raises for a failed API call.

    ``retry_after`` is the ``Retry-After`` response header in seconds, when
    the server sent one (429 always does; 503 does when an expensive route
    is refusing work because the backend's Redis is down). ``None``
    otherwise.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        request_id: str | None = None,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        self.retry_after = retry_after

    def __str__(self) -> str:  # pragma: no cover - trivial
        if self.status_code:
            return f"[{self.status_code}] {self.message}"
        return self.message


class APIConnectionError(AlicerceLabsError):
    """The request never got an HTTP response: DNS failure, connection
    refused or reset, TLS error. ``status_code`` is ``None``."""


class APITimeoutError(APIConnectionError):
    """The request exceeded the client's ``timeout``."""


class ValidationError(AlicerceLabsError):
    """400: the request itself was rejected (bad params, bad body, an
    operation the API doesn't allow, like a blocked EdgeDB PRAGMA or a
    Docker-based cron job)."""


class AuthenticationError(AlicerceLabsError):
    """401: missing or invalid token/API key."""


class ForbiddenError(AlicerceLabsError):
    """403: authenticated, but not allowed. The worker start/stop
    endpoints of Cron and UpTime are admin-only and answer this for any
    other account."""


class NotFoundError(AlicerceLabsError):
    """404: the thing you asked for doesn't exist."""


class QuotaExceededError(AlicerceLabsError):
    """413: the account's storage quota is used up. KV answers this when
    the sum of every key and value passes the account limit (32 MB by
    default); Queue answers it when the sum of every queue passes its limit
    (64 MB by default) or when pushing would create a queue past the
    per-account queue limit (100 by default). Freeing space (deleting keys,
    draining or deleting queues) is the fix; retrying won't help."""


class RateLimitError(AlicerceLabsError):
    """429: request quota exceeded. ``retry_after`` is seconds until the
    hourly or daily window that ran out resets."""


class ServiceUnavailableError(AlicerceLabsError):
    """503: a dependency of this endpoint isn't configured or is
    temporarily down. Expensive routes (Imagem, Functions deploy/invoke,
    EdgeDB query, Cron create/update/trigger, Email verify, Templating,
    Maps, CEP distance) refuse work with 503 and ``retry_after`` set when
    the backend can't count usage."""


class ServerError(AlicerceLabsError):
    """Any other 5xx. Functions ``invoke`` answers 500 when the function
    exits non-zero, writes something that isn't a valid envelope, or writes
    more than 1 MB to stdout."""


_STATUS_ERRORS: dict[int, type[AlicerceLabsError]] = {
    400: ValidationError,
    401: AuthenticationError,
    403: ForbiddenError,
    404: NotFoundError,
    413: QuotaExceededError,
    429: RateLimitError,
    503: ServiceUnavailableError,
}


def _error_for_status(status_code: int) -> type[AlicerceLabsError]:
    if status_code in _STATUS_ERRORS:
        return _STATUS_ERRORS[status_code]
    if status_code >= 500:
        return ServerError
    return AlicerceLabsError
