"""Tests for the core request/error-handling machinery every resource
shares — see test_resources.py for coverage of the resource wrappers
themselves."""

from __future__ import annotations

import pytest

from alicercelabs import (
    AlicerceLabs,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    ServiceUnavailableError,
    ValidationError,
)
from conftest import envelope, error_envelope


def test_successful_call_unwraps_data(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (
        200,
        envelope({"ip": "8.8.8.8", "version": 4, "scope": "public", "routable": True}),
        "application/json",
    )

    client = AlicerceLabs(api_key="tok", api_base=base)
    result = client.ip.lookup("8.8.8.8")

    assert result == {"ip": "8.8.8.8", "version": 4, "scope": "public", "routable": True}


def test_sends_bearer_header(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (200, envelope({}), "application/json")

    client = AlicerceLabs(api_key="alk_abc123", api_base=base)
    client.ip.lookup("8.8.8.8")

    assert handler.last_request["headers"]["Authorization"] == "Bearer alk_abc123"


@pytest.mark.parametrize(
    "status,exc_type",
    [
        (400, ValidationError),
        (401, AuthenticationError),
        (404, NotFoundError),
        (503, ServiceUnavailableError),
    ],
)
def test_error_status_maps_to_typed_exception(server, status, exc_type):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (status, error_envelope("something went wrong"), "application/json")

    client = AlicerceLabs(api_key="tok", api_base=base)
    with pytest.raises(exc_type) as exc_info:
        client.ip.lookup("8.8.8.8")

    assert exc_info.value.status_code == status
    assert exc_info.value.message == "something went wrong"


def test_rate_limit_error_carries_retry_after(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (429, error_envelope("rate limit exceeded"), "application/json")

    client = AlicerceLabs(api_key="tok", api_base=base)
    with pytest.raises(RateLimitError) as exc_info:
        client.ip.lookup("8.8.8.8")

    assert exc_info.value.retry_after == 60


def test_none_params_are_dropped_not_sent_as_literal_none(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/01310100"] = (200, envelope({}), "application/json")

    client = AlicerceLabs(api_key="tok", api_base=base)
    client.cep.get("01310100")  # ddd defaults False -> None -> dropped

    assert "ddd" not in handler.last_request["path"]


def test_binary_response_headers_are_case_insensitive(server):
    handler, base = server
    handler.routes["GET /api/v1/qrcode"] = (
        200,
        b"\x89PNGfakepngbytes",
        "image/png",
        {"X-Request-Id": "abc123"},
    )

    client = AlicerceLabs(api_key="tok", api_base=base)
    result = client.qrcode.generate("hello")

    # the server (and HTTP/2 in general) may send this in any casing —
    # requests already lowercases everything internally, so reading it
    # back has to work regardless of how the caller spells it
    assert result.headers["X-Request-Id"] == "abc123"
    assert result.headers["x-request-id"] == "abc123"
