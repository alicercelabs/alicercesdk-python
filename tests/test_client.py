"""Tests for the core request/error-handling machinery every resource
shares — see test_resources.py for coverage of the resource wrappers
themselves."""

from __future__ import annotations

import socket

import pytest
import requests
from conftest import envelope, error_envelope

from alicercelabs import (
    AlicerceLabs,
    AlicerceLabsError,
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    ForbiddenError,
    NotFoundError,
    QuotaExceededError,
    RateLimitError,
    ServerError,
    ServiceUnavailableError,
    ValidationError,
    __version__,
)


def fast_client(base, **kwargs):
    client = AlicerceLabs(api_key="tok", api_base=base, account_base=base, **kwargs)
    client._retry_base_delay = 0.001
    return client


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
        (403, ForbiddenError),
        (404, NotFoundError),
        (413, QuotaExceededError),
        (500, ServerError),
        (503, ServiceUnavailableError),
        (504, ServerError),
    ],
)
def test_error_status_maps_to_typed_exception(server, status, exc_type):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (status, error_envelope("something went wrong"), "application/json")

    client = AlicerceLabs(api_key="tok", api_base=base, max_retries=0)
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


def test_kv_storage_quota_raises_quota_exceeded(server):
    handler, base = server
    handler.routes["PUT /api/v1/kv/grande"] = (
        413,
        error_envelope("cota de armazenamento do KV esgotada"),
        "application/json",
    )
    client = fast_client(base)
    with pytest.raises(QuotaExceededError) as exc_info:
        client.kv.put("grande", "x" * 10)
    assert exc_info.value.status_code == 413
    assert len(handler.requests) == 1


def test_fail_closed_503_carries_retry_after_and_is_not_waited_out(server):
    handler, base = server
    handler.routes["POST /api/v1/edgedb/db/query"] = (
        503,
        error_envelope("controle de uso de edgedb/query indisponível no momento"),
        "application/json",
        {"Retry-After": "30"},
    )
    client = fast_client(base)
    with pytest.raises(ServiceUnavailableError) as exc_info:
        client.edgedb.query("db", "SELECT 1")
    assert exc_info.value.retry_after == 30
    assert len(handler.requests) == 1


def test_get_503_is_retried_then_succeeds(server):
    handler, base = server
    handler.routes["GET /api/v1/kv/tema"] = [
        (503, error_envelope("indisponível"), "application/json"),
        (502, b"bad gateway", "text/html"),
        (200, envelope({"key": "tema", "value": "escuro"}), "application/json"),
    ]
    assert fast_client(base).kv.get("tema") == "escuro"
    assert len(handler.requests) == 3


def test_get_503_with_short_retry_after_is_retried(server):
    handler, base = server
    handler.routes["GET /api/v1/kv/tema"] = [
        (503, error_envelope("indisponível"), "application/json", {"Retry-After": "0"}),
        (200, envelope({"key": "tema", "value": "escuro"}), "application/json"),
    ]
    assert fast_client(base).kv.get("tema") == "escuro"
    assert len(handler.requests) == 2


def test_retries_give_up_after_max_retries(server):
    handler, base = server
    handler.routes["GET /api/v1/kv/tema"] = (503, error_envelope("indisponível"), "application/json")
    with pytest.raises(ServiceUnavailableError):
        fast_client(base, max_retries=1).kv.get("tema")
    assert len(handler.requests) == 2


def test_post_503_is_not_retried(server):
    handler, base = server
    handler.routes["POST /api/v1/queue/fila/push"] = (503, error_envelope("erro ao gravar na fila"), "application/json")
    with pytest.raises(ServiceUnavailableError):
        fast_client(base).queue.push("fila", "x")
    assert len(handler.requests) == 1


def test_429_with_short_retry_after_is_retried_even_for_post(server):
    handler, base = server
    handler.routes["POST /api/v1/queue/fila/push"] = [
        (429, error_envelope("limite"), "application/json", {"Retry-After": "0"}),
        (200, envelope({"message": "enfileirado"}), "application/json"),
    ]
    fast_client(base).queue.push("fila", "x")
    assert len(handler.requests) == 2


def test_retry_after_http_date_is_parsed(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (
        429,
        error_envelope("limite"),
        "application/json",
        {"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"},
    )
    with pytest.raises(RateLimitError) as exc_info:
        AlicerceLabs(api_base=base, max_retries=0).ip.lookup("8.8.8.8")
    assert exc_info.value.retry_after == 0


def test_connection_error_is_typed():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    client = fast_client(f"http://127.0.0.1:{port}", max_retries=1)
    with pytest.raises(APIConnectionError) as exc_info:
        client.ip.lookup("8.8.8.8")
    assert isinstance(exc_info.value, AlicerceLabsError)
    assert exc_info.value.status_code is None


def test_timeout_is_typed():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    try:
        port = sock.getsockname()[1]
        client = fast_client(f"http://127.0.0.1:{port}", timeout=0.2, max_retries=0)
        with pytest.raises(APITimeoutError):
            client.ip.lookup("8.8.8.8")
    finally:
        sock.close()


def test_non_json_success_body_is_typed_error(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (200, b"<html>proxy</html>", "text/html")
    with pytest.raises(AlicerceLabsError) as exc_info:
        fast_client(base).ip.lookup("8.8.8.8")
    assert exc_info.value.status_code == 200


def test_sends_user_agent_with_version_and_suffix(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (200, envelope({}), "application/json")
    AlicerceLabs(api_base=base, user_agent="meuapp/1.2").ip.lookup("8.8.8.8")
    ua = handler.last_request["headers"]["User-Agent"]
    assert ua.startswith(f"alicercelabs-python/{__version__} ")
    assert ua.endswith(" meuapp/1.2")


def test_login_goes_through_the_client_session_with_basic_auth(server):
    handler, base = server
    handler.routes["POST /api/v1/user/login"] = (200, envelope({"token": "login-token"}), "application/json")
    session = requests.Session()
    session.headers["X-Proxy-Tag"] = "abc"
    client = AlicerceLabs(api_key="old-token", api_base=base, session=session)
    client.auth.login("voce", "senha1234")
    headers = handler.last_request["headers"]
    assert headers["X-Proxy-Tag"] == "abc"
    assert headers["Authorization"].startswith("Basic ")
    assert client.api_key == "login-token"


def test_repr_does_not_leak_api_key():
    client = AlicerceLabs(api_key="alk_secret")
    assert "alk_secret" not in repr(client)
