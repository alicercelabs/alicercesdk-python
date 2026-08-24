"""One representative call per resource file, proving each group's
wiring — method name, HTTP verb, path, and unwrapping — is correct. The
request/error-handling machinery itself is covered exhaustively in
test_client.py, so this file doesn't re-test that per endpoint.
"""

from __future__ import annotations

from alicercelabs import AlicerceLabs
from conftest import envelope


def client_for(server):
    _, base = server
    return AlicerceLabs(api_key="tok", api_base=base, account_base=base)


# ---- lookups.py ----


def test_cep_get(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/01310100"] = (
        200,
        envelope({"cep": "01310100", "logradouro": "Avenida Paulista"}),
        "application/json",
    )
    result = client_for(server).cep.get("01310100")
    assert result["logradouro"] == "Avenida Paulista"


def test_trust_check_passes_cnpj_query_param(server):
    handler, base = server
    handler.routes["GET /api/v1/trust/exemplo.com"] = (200, envelope({"score": 90}), "application/json")
    client_for(server).trust.check("exemplo.com", cnpj="00000000000000")
    assert "cnpj=00000000000000" in handler.last_request["path"]


# ---- storage.py ----


def test_kv_put_then_get(server):
    handler, base = server
    handler.routes["PUT /api/v1/kv/tema"] = (200, envelope({"message": "gravado"}), "application/json")
    handler.routes["GET /api/v1/kv/tema"] = (200, envelope({"key": "tema", "value": "escuro"}), "application/json")

    client = client_for(server)
    client.kv.put("tema", "escuro")
    assert client.kv.get("tema") == "escuro"


def test_queue_pull_returns_none_on_empty(server):
    handler, base = server
    handler.routes["POST /api/v1/queue/fila/pull"] = (
        404,
        b'{"success": false, "error": "fila vazia"}',
        "application/json",
    )
    assert client_for(server).queue.pull("fila") is None


# ---- jobs.py ----


def test_cron_list(server):
    handler, base = server
    handler.routes["GET /api/v1/cron/jobs"] = (200, envelope([{"id": "1", "name": "job"}]), "application/json")
    jobs = client_for(server).cron.list()
    assert jobs[0]["name"] == "job"


# ---- media.py (binary responses) ----


def test_qrcode_generate_returns_binary_response(server):
    handler, base = server
    handler.routes["GET /api/v1/qrcode"] = (200, b"\x89PNGfakepngbytes", "image/png")
    result = client_for(server).qrcode.generate("hello")
    assert result.content == b"\x89PNGfakepngbytes"
    assert result.content_type == "image/png"


def test_imagem_transform_requires_exactly_one_source():
    client = AlicerceLabs(api_key="tok")
    try:
        client.imagem.transform()  # neither image= nor url=
        assert False, "expected ValueError"
    except ValueError:
        pass
    try:
        client.imagem.transform(image=b"x", url="https://exemplo.com/a.png")  # both
        assert False, "expected ValueError"
    except ValueError:
        pass


# ---- compute.py ----


def test_functions_invoke_returns_binary_response(server):
    handler, base = server
    handler.routes["POST /api/v1/functions/echo/invoke"] = (200, b"ola de volta", "text/plain")
    result = client_for(server).functions.invoke("echo", "ola")
    assert result.content == b"ola de volta"


# ---- account.py ----


def test_auth_register_stores_token_on_client(server):
    handler, base = server
    handler.routes["POST /api/v1/user/register"] = (
        201,
        envelope({"user": {"id": 1, "username": "voce"}, "token": "new-token"}),
        "application/json",
    )
    client = client_for(server)
    client.auth.register("voce", "voce@exemplo.com", "senha1234")
    assert client.api_key == "new-token"


def test_account_usage(server):
    handler, base = server
    handler.routes["GET /api/v1/account/usage"] = (
        200,
        envelope([{"api": "cep", "operation": "lookup", "request_count": 42}]),
        "application/json",
    )
    rows = client_for(server).account.usage(days=7)
    assert rows[0]["request_count"] == 42
    assert "days=7" in handler.last_request["path"]


def test_account_api_keys_create(server):
    handler, base = server
    handler.routes["POST /api/v1/account/apikeys"] = (
        201,
        envelope({"key": "alk_raw", "api_key": {"id": 1, "name": "ci"}}),
        "application/json",
    )
    result = client_for(server).account.api_keys.create("ci")
    assert result["key"] == "alk_raw"
