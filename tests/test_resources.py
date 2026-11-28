"""One test per API method — every endpoint the SDK exposes gets a route
and a real HTTP request through the threaded test server in conftest.py.
test_client.py covers the request/error-handling machinery itself (auth
header, param encoding, error mapping) — this file is just breadth: 62
methods, 62 checks that the right verb hits the right path and unwraps
the right field.
"""

from __future__ import annotations

import json

from conftest import envelope

from alicercelabs import AlicerceLabs


def client_for(server):
    _, base = server
    return AlicerceLabs(api_key="tok", api_base=base, account_base=base)


# ---- ip ----


def test_ip_lookup(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/8.8.8.8"] = (
        200,
        envelope({"ip": "8.8.8.8", "version": 4, "scope": "public", "routable": True}),
        "application/json",
    )
    result = client_for(server).ip.lookup("8.8.8.8")
    assert result["scope"] == "public"


def test_ip_self(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/self"] = (200, envelope({"ip": "203.0.113.9"}), "application/json")
    result = client_for(server).ip.self()
    assert result["ip"] == "203.0.113.9"


def test_ip_self_ip(server):
    handler, base = server
    handler.routes["GET /api/v1/ip/self/ip"] = (200, b"203.0.113.9\n", "text/plain; charset=utf-8")
    assert client_for(server).ip.self_ip() == "203.0.113.9"


def test_ip_batch(server):
    handler, base = server
    handler.routes["POST /api/v1/ip/batch"] = (
        200,
        envelope(
            {
                "results": [
                    {"ip": "8.8.8.8", "success": True, "data": {"ip": "8.8.8.8", "scope": "public"}},
                    {"ip": "not-an-ip", "success": False, "error": {"code": "INVALID_IP", "message": "invalid IP address format"}},
                ]
            }
        ),
        "application/json",
    )
    result = client_for(server).ip.batch(["8.8.8.8", "not-an-ip"])
    assert len(result) == 2
    assert result[0]["success"] is True
    assert result[1]["success"] is False


# ---- cnpj ----


def test_cnpj_get(server):
    handler, base = server
    handler.routes["GET /api/v1/cnpj/33683111000280"] = (
        200,
        envelope({"cnpj": "33683111000280", "razao_social": "SERVICO FEDERAL DE PROCESSAMENTO DE DADOS (SERPRO)"}),
        "application/json",
    )
    result = client_for(server).cnpj.get("33683111000280")
    assert result["razao_social"] == "SERVICO FEDERAL DE PROCESSAMENTO DE DADOS (SERPRO)"


def test_cnpj_get_strips_punctuation(server):
    handler, base = server
    handler.routes["GET /api/v1/cnpj/33683111000280"] = (200, envelope({"cnpj": "33683111000280"}), "application/json")
    client_for(server).cnpj.get("33.683.111/0002-80")
    assert handler.last_request["path"] == "/api/v1/cnpj/33683111000280"


# ---- cpf ----


def test_cpf_get(server):
    handler, base = server
    handler.routes["GET /api/v1/cpf/10723555079"] = (
        200,
        envelope({"cpf": "10723555079", "valido": True, "regiao_fiscal": 0, "estados": ["RS"]}),
        "application/json",
    )
    result = client_for(server).cpf.get("10723555079")
    assert result["valido"] is True
    assert result["estados"] == ["RS"]


# ---- feriados ----


def test_feriados_list(server):
    handler, base = server
    handler.routes["GET /api/v1/feriados/2026"] = (
        200,
        envelope([{"data": "2026-01-01", "nome": "Confraternização Universal", "tipo": "fixo"}]),
        "application/json",
    )
    result = client_for(server).feriados.list(2026)
    assert result[0]["data"] == "2026-01-01"


def test_cnpj_get_alphanumeric_keeps_letters(server):
    handler, base = server
    handler.routes["GET /api/v1/cnpj/12ABC34501DE35"] = (200, envelope({"cnpj": "12ABC34501DE35"}), "application/json")
    client_for(server).cnpj.get("12.ABC.345/01DE-35")
    assert handler.last_request["path"] == "/api/v1/cnpj/12ABC34501DE35"


# ---- dias uteis ----


def test_diasuteis_count(server):
    handler, base = server
    handler.routes["GET /api/v1/diasuteis"] = (
        200,
        envelope({"dias_uteis": ["2026-01-02", "2026-01-05"], "total": 2}),
        "application/json",
    )
    result = client_for(server).diasuteis.count("2026-01-01", "2026-01-05")
    assert result["total"] == 2


def test_diasuteis_count_facultativos(server):
    handler, base = server
    handler.routes["GET /api/v1/diasuteis"] = (
        200,
        envelope({"dias_uteis": [], "total": 0}),
        "application/json",
    )
    client_for(server).diasuteis.count("2026-02-16", "2026-02-20")
    assert "facultativos" not in handler.last_request["path"]
    client_for(server).diasuteis.count("2026-02-16", "2026-02-20", facultativos=False)
    assert "facultativos=false" in handler.last_request["path"]


# ---- isbn ----


def test_isbn_get(server):
    handler, base = server
    handler.routes["GET /api/v1/isbn/9788545702870"] = (
        200,
        envelope({"isbn": "9788545702870", "titulo": "Akira vol. 1", "meta": {"fonte": "open-library"}}),
        "application/json",
    )
    result = client_for(server).isbn.get("9788545702870")
    assert result["titulo"] == "Akira vol. 1"


# ---- ibge ----


def test_ibge_estado(server):
    handler, base = server
    handler.routes["GET /api/v1/ibge/uf/SP"] = (
        200,
        envelope({"id": 35, "sigla": "SP", "nome": "São Paulo", "regiao": {"id": 3, "sigla": "SE", "nome": "Sudeste"}}),
        "application/json",
    )
    result = client_for(server).ibge.estado("SP")
    assert result["nome"] == "São Paulo"


def test_ibge_municipios(server):
    handler, base = server
    handler.routes["GET /api/v1/ibge/municipios/SP"] = (
        200,
        envelope([{"codigo_ibge": 3550308, "nome": "São Paulo", "uf": "SP"}]),
        "application/json",
    )
    result = client_for(server).ibge.municipios("SP")
    assert result[0]["nome"] == "São Paulo"


# ---- bancos ----


def test_bancos_get(server):
    handler, base = server
    handler.routes["GET /api/v1/bancos/1"] = (
        200,
        envelope({"ispb": "00000000", "codigo": "1", "nome": "BCO DO BRASIL S.A.", "participa_compe": True}),
        "application/json",
    )
    result = client_for(server).bancos.get("1")
    assert result["nome"] == "BCO DO BRASIL S.A."


# ---- ncm ----


def test_ncm_get(server):
    handler, base = server
    handler.routes["GET /api/v1/ncm/33051000"] = (
        200,
        envelope({"codigo": "3305.10.00", "descricao": "- Xampus"}),
        "application/json",
    )
    result = client_for(server).ncm.get("33051000")
    assert result["descricao"] == "- Xampus"


def test_ncm_list(server):
    handler, base = server
    handler.routes["GET /api/v1/ncm"] = (
        200,
        envelope([{"codigo": "3305.10.00", "descricao": "- Xampus"}]),
        "application/json",
    )
    result = client_for(server).ncm.list()
    assert result[0]["codigo"] == "3305.10.00"


# ---- oms ----


def test_oms_cid10(server):
    handler, base = server
    handler.routes["GET /api/v1/oms/cid10/A00.0"] = (
        200,
        envelope({"codigo": "A00.0", "nome": "Cólera devida a Vibrio cholerae 01, biótipo cholerae"}),
        "application/json",
    )
    result = client_for(server).oms.cid10("A00.0")
    assert result["codigo"] == "A00.0"


def test_oms_list(server):
    handler, base = server
    handler.routes["GET /api/v1/oms/cid10"] = (200, envelope(None), "application/json")
    assert client_for(server).oms.list() == []


# ---- cambio ----


def test_cambio_get(server):
    handler, base = server
    handler.routes["GET /api/v1/cambio/USD/2026-08-25"] = (
        200,
        envelope({"moeda": "USD", "data": "2026-08-25", "cotacoes": [], "meta": {"fonte": "bcb"}}),
        "application/json",
    )
    result = client_for(server).cambio.get("USD", "2026-08-25")
    assert result["meta"]["fonte"] == "bcb"


# ---- taxas ----


def test_taxas_get(server):
    handler, base = server
    handler.routes["GET /api/v1/taxas/selic"] = (
        200,
        envelope({"nome": "selic", "valor": 14.25, "data": "2026-08-26"}),
        "application/json",
    )
    result = client_for(server).taxas.get("selic")
    assert result["valor"] == 14.25


def test_taxas_serie(server):
    handler, base = server
    handler.routes["GET /api/v1/taxas/igpm/serie"] = (
        200,
        envelope([{"data": "2026-05-01", "valor": 0.84}]),
        "application/json",
    )
    result = client_for(server).taxas.serie("igpm", "2026-05-01", "2026-06-01")
    assert result[0]["valor"] == 0.84


# ---- registrobr ----


def test_registrobr_get(server):
    handler, base = server
    handler.routes["GET /api/v1/registrobr/brasilapi.com.br"] = (
        200,
        envelope({"dominio": "brasilapi.com.br", "disponivel": False, "meta": {"fonte": "registro.br"}}),
        "application/json",
    )
    result = client_for(server).registrobr.get("brasilapi.com.br")
    assert result["disponivel"] is False


# ---- pix ----


def test_pix_participantes(server):
    handler, base = server
    handler.routes["GET /api/v1/pix/participantes"] = (
        200,
        envelope([{"ispb": "00360305", "nome": "CAIXA ECONOMICA FEDERAL"}]),
        "application/json",
    )
    result = client_for(server).pix.participantes()
    assert result[0]["nome"] == "CAIXA ECONOMICA FEDERAL"


# ---- cep ----


def test_cep_get(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/01310100"] = (
        200,
        envelope({"cep": "01310100", "logradouro": "Avenida Paulista"}),
        "application/json",
    )
    result = client_for(server).cep.get("01310100")
    assert result["logradouro"] == "Avenida Paulista"


def test_cep_search(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/busca"] = (200, envelope([{"cep": "01310100"}]), "application/json")
    result = client_for(server).cep.search("SP", "São Paulo", "Avenida Paulista")
    assert result[0]["cep"] == "01310100"


def test_cep_cities(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/cidades"] = (200, envelope(["São Paulo", "Campinas"]), "application/json")
    result = client_for(server).cep.cities("SP")
    assert result == ["São Paulo", "Campinas"]


def test_cep_neighborhoods(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/bairros"] = (200, envelope(["Bela Vista", "Jardins"]), "application/json")
    result = client_for(server).cep.neighborhoods("SP", "São Paulo")
    assert result == ["Bela Vista", "Jardins"]


def test_cep_distance(server):
    handler, base = server
    handler.routes["GET /api/v1/cep/distance/01310100/13083010"] = (
        200,
        envelope({"distance_km": 96.4}),
        "application/json",
    )
    result = client_for(server).cep.distance("01310100", "13083010")
    assert result["distance_km"] == 96.4


def test_cep_bulk(server):
    handler, base = server
    handler.routes["POST /api/v1/cep/lote"] = (
        200,
        envelope([{"cep": "01310100", "endereco": {"logradouro": "Avenida Paulista"}}]),
        "application/json",
    )
    result = client_for(server).cep.bulk(["01310100"])
    assert "01310100" in handler.last_request["body"].decode()
    assert result[0]["endereco"]["logradouro"] == "Avenida Paulista"


# ---- dns ----


def test_dns_lookup(server):
    handler, base = server
    handler.routes["GET /api/v1/dns/exemplo.com"] = (200, envelope({"domain": "exemplo.com"}), "application/json")
    result = client_for(server).dns.lookup("exemplo.com")
    assert result["domain"] == "exemplo.com"


# ---- email ----


def test_email_verify(server):
    handler, base = server
    handler.routes["GET /api/v1/email/verify"] = (
        200,
        envelope({"email": "gente@exemplo.com", "valid": True}),
        "application/json",
    )
    result = client_for(server).email.verify("gente@exemplo.com")
    assert result["valid"] is True


# ---- ssl ----


def test_ssl_check(server):
    handler, base = server
    handler.routes["GET /api/v1/ssl/exemplo.com"] = (
        200,
        envelope({"domain": "exemplo.com", "is_valid": True}),
        "application/json",
    )
    result = client_for(server).ssl.check("exemplo.com")
    assert result["is_valid"] is True


# ---- maps ----


def test_maps_geocode(server):
    handler, base = server
    handler.routes["GET /api/v1/maps/geocode"] = (
        200,
        envelope({"address": "Avenida Paulista, 1000", "lat": -23.56}),
        "application/json",
    )
    result = client_for(server).maps.geocode("Avenida Paulista, 1000")
    assert result["lat"] == -23.56


def test_maps_reverse(server):
    handler, base = server
    handler.routes["GET /api/v1/maps/reverse"] = (
        200,
        envelope({"address": "Avenida Paulista, 1000"}),
        "application/json",
    )
    result = client_for(server).maps.reverse(-23.56, -46.65)
    assert result["address"] == "Avenida Paulista, 1000"


def test_maps_route(server):
    handler, base = server
    handler.routes["GET /api/v1/maps/route"] = (
        200,
        envelope({"distance_km": 12.3, "duration_min": 25}),
        "application/json",
    )
    result = client_for(server).maps.route("-23.56,-46.65", "-23.5,-46.6")
    assert result["duration_min"] == 25


# ---- trust ----


def test_trust_check_passes_cnpj_query_param(server):
    handler, base = server
    handler.routes["GET /api/v1/trust/exemplo.com"] = (200, envelope({"score": 90}), "application/json")
    client_for(server).trust.check("exemplo.com", cnpj="00000000000000")
    assert "cnpj=00000000000000" in handler.last_request["path"]


# ---- kv ----


def test_kv_list(server):
    handler, base = server
    handler.routes["GET /api/v1/kv"] = (200, envelope({"keys": ["tema"], "total": 1}), "application/json")
    result = client_for(server).kv.list()
    assert result["keys"] == ["tema"]


def test_kv_put_then_get(server):
    handler, base = server
    handler.routes["PUT /api/v1/kv/tema"] = (200, envelope({"message": "gravado"}), "application/json")
    handler.routes["GET /api/v1/kv/tema"] = (200, envelope({"key": "tema", "value": "escuro"}), "application/json")

    client = client_for(server)
    client.kv.put("tema", "escuro")
    assert client.kv.get("tema") == "escuro"


def test_kv_key_is_path_escaped(server):
    handler, base = server
    handler.routes["DELETE /api/v1/kv/cache%231%3Fx%2Fy%20%25%C3%A7"] = (200, envelope({}), "application/json")
    client_for(server).kv.delete("cache#1?x/y %ç")
    assert handler.last_request["path"] == "/api/v1/kv/cache%231%3Fx%2Fy%20%25%C3%A7"


def test_kv_delete(server):
    handler, base = server
    handler.routes["DELETE /api/v1/kv/tema"] = (200, envelope({}), "application/json")
    client_for(server).kv.delete("tema")
    assert handler.last_request["method"] == "DELETE"


# ---- queue ----


def test_queue_push(server):
    handler, base = server
    handler.routes["POST /api/v1/queue/fila/push"] = (200, envelope({}), "application/json")
    client_for(server).queue.push("fila", "pedido-123")
    assert b"pedido-123" in handler.last_request["body"]


def test_queue_pull_returns_none_on_empty(server):
    handler, base = server
    handler.routes["POST /api/v1/queue/fila/pull"] = (
        404,
        b'{"success": false, "error": "fila vazia"}',
        "application/json",
    )
    assert client_for(server).queue.pull("fila") is None


def test_queue_stats(server):
    handler, base = server
    handler.routes["GET /api/v1/queue/fila/stats"] = (200, envelope({"name": "fila", "depth": 3}), "application/json")
    result = client_for(server).queue.stats("fila")
    assert result["depth"] == 3


def test_queue_delete(server):
    handler, base = server
    handler.routes["DELETE /api/v1/queue/fila"] = (200, envelope({}), "application/json")
    client_for(server).queue.delete("fila")
    assert handler.last_request["method"] == "DELETE"


# ---- edgedb ----


def test_edgedb_list(server):
    handler, base = server
    handler.routes["GET /api/v1/edgedb"] = (
        200,
        envelope({"databases": [{"name": "meubanco", "size_bytes": 4096}]}),
        "application/json",
    )
    result = client_for(server).edgedb.list()
    assert result[0]["name"] == "meubanco"


def test_edgedb_query(server):
    handler, base = server
    handler.routes["POST /api/v1/edgedb/meubanco/query"] = (
        200,
        envelope({"columns": ["id", "nome"], "rows": [[1, "Fulano"]]}),
        "application/json",
    )
    result = client_for(server).edgedb.query("meubanco", "SELECT * FROM t")
    assert len(result["columns"]) == 2
    assert len(result["rows"]) == 1
    assert result["truncated"] is False


def test_edgedb_query_truncated(server):
    handler, base = server
    handler.routes["POST /api/v1/edgedb/meubanco/query"] = (
        200,
        envelope({"columns": ["id"], "rows": [[1], [2]], "truncated": True}),
        "application/json",
    )
    result = client_for(server).edgedb.query("meubanco", "SELECT id FROM t")
    assert result["truncated"] is True


def test_edgedb_query_empty_select_has_rows(server):
    handler, base = server
    handler.routes["POST /api/v1/edgedb/meubanco/query"] = (200, envelope({"columns": ["id"]}), "application/json")
    result = client_for(server).edgedb.query("meubanco", "SELECT id FROM t WHERE 0")
    assert result == {"columns": ["id"], "rows": [], "truncated": False}


def test_edgedb_query_write_fills_zeros(server):
    handler, base = server
    handler.routes["POST /api/v1/edgedb/meubanco/query"] = (200, envelope({}), "application/json")
    result = client_for(server).edgedb.query("meubanco", "CREATE TABLE t (id INTEGER)")
    assert result == {"rows_affected": 0, "last_insert_id": 0}


def test_edgedb_delete(server):
    handler, base = server
    handler.routes["DELETE /api/v1/edgedb/meubanco"] = (200, envelope({}), "application/json")
    client_for(server).edgedb.delete("meubanco")
    assert handler.last_request["method"] == "DELETE"


# ---- cron ----


def test_cron_create(server):
    handler, base = server
    handler.routes["POST /api/v1/cron/jobs"] = (201, envelope({"id": "1", "name": "job"}), "application/json")
    result = client_for(server).cron.create(
        name="job", schedule="@daily", image_source="minha-funcao", command="--formato csv", env_vars={"A": "1"}
    )
    assert result["id"] == "1"
    body = json.loads(handler.last_request["body"])
    assert body == {
        "name": "job",
        "schedule": "@daily",
        "image_type": "function",
        "image_source": "minha-funcao",
        "command": "--formato csv",
        "env_vars": {"A": "1"},
    }


def test_cron_create_keeps_explicit_fields_and_extra(server):
    handler, base = server
    handler.routes["POST /api/v1/cron/jobs"] = (201, envelope({"id": "1"}), "application/json")
    client_for(server).cron.create(
        "job",
        "0 9 * * 1-5",
        "relatorio",
        memory_limit="128m",
        timeout_sec=900,
        missed_runs="run_once",
        allow_concurrent=False,
        cpu_limit="1",
    )
    body = json.loads(handler.last_request["body"])
    assert body["memory_limit"] == "128m"
    assert body["timeout_sec"] == 900
    assert body["missed_runs"] == "run_once"
    assert body["allow_concurrent"] is False
    assert body["cpu_limit"] == "1"


def test_cron_list(server):
    handler, base = server
    handler.routes["GET /api/v1/cron/jobs"] = (200, envelope([{"id": "1", "name": "job"}]), "application/json")
    jobs = client_for(server).cron.list()
    assert jobs[0]["name"] == "job"
    assert "?" not in handler.last_request["path"]


def test_cron_list_pagination_params(server):
    handler, base = server
    handler.routes["GET /api/v1/cron/jobs"] = (200, envelope([]), "application/json")
    client_for(server).cron.list(limit=200, offset=400)
    assert "limit=200" in handler.last_request["path"]
    assert "offset=400" in handler.last_request["path"]


def test_cron_iter_all_walks_every_page(server):
    handler, base = server
    handler.routes["GET /api/v1/cron/jobs"] = [
        (200, envelope([{"id": "1"}, {"id": "2"}]), "application/json"),
        (200, envelope([{"id": "3"}]), "application/json"),
    ]
    ids = [j["id"] for j in client_for(server).cron.iter_all(page_size=2)]
    assert ids == ["1", "2", "3"]
    assert "offset=0" in handler.requests[0]["path"]
    assert "offset=2" in handler.requests[1]["path"]


def test_cron_get(server):
    handler, base = server
    handler.routes["GET /api/v1/cron/jobs/1"] = (200, envelope({"id": "1", "name": "job"}), "application/json")
    result = client_for(server).cron.get("1")
    assert result["id"] == "1"


def test_cron_update(server):
    handler, base = server
    handler.routes["PUT /api/v1/cron/jobs/1"] = (200, envelope({"id": "1", "name": "job-renomeado"}), "application/json")
    result = client_for(server).cron.update("1", name="job-renomeado", schedule="@daily", image_source="minha-funcao")
    assert result["name"] == "job-renomeado"
    body = json.loads(handler.last_request["body"])
    assert body["image_type"] == "function"
    assert body["image_source"] == "minha-funcao"


def test_cron_delete(server):
    handler, base = server
    handler.routes["DELETE /api/v1/cron/jobs/1"] = (200, envelope({}), "application/json")
    client_for(server).cron.delete("1")
    assert handler.last_request["method"] == "DELETE"


def test_cron_trigger(server):
    handler, base = server
    handler.routes["POST /api/v1/cron/jobs/1/trigger"] = (200, envelope({}), "application/json")
    client_for(server).cron.trigger("1")
    assert handler.last_request["path"] == "/api/v1/cron/jobs/1/trigger"


def test_cron_worker_status(server):
    handler, base = server
    handler.routes["GET /api/v1/cron/worker/status"] = (200, envelope({"running": True}), "application/json")
    result = client_for(server).cron.worker_status()
    assert result["running"] is True


def test_cron_worker_start(server):
    handler, base = server
    handler.routes["POST /api/v1/cron/worker/start"] = (200, envelope({}), "application/json")
    client_for(server).cron.worker_start()
    assert handler.last_request["path"] == "/api/v1/cron/worker/start"


def test_cron_worker_stop(server):
    handler, base = server
    handler.routes["POST /api/v1/cron/worker/stop"] = (200, envelope({}), "application/json")
    client_for(server).cron.worker_stop()
    assert handler.last_request["path"] == "/api/v1/cron/worker/stop"


# ---- uptime ----


def test_uptime_create(server):
    handler, base = server
    handler.routes["POST /api/v1/uptime/monitors"] = (
        200,
        envelope({"id": "1", "url": "https://exemplo.com"}),
        "application/json",
    )
    result = client_for(server).uptime.create("https://exemplo.com")
    assert result["id"] == "1"


def test_uptime_list(server):
    handler, base = server
    handler.routes["GET /api/v1/uptime/monitors"] = (
        200,
        envelope([{"id": "1", "url": "https://exemplo.com"}]),
        "application/json",
    )
    result = client_for(server).uptime.list()
    assert result[0]["id"] == "1"


def test_uptime_iter_all(server):
    handler, base = server
    handler.routes["GET /api/v1/uptime/monitors"] = [
        (200, envelope([{"id": "1"}]), "application/json"),
        (200, envelope([]), "application/json"),
    ]
    ids = [m["id"] for m in client_for(server).uptime.iter_all(page_size=1)]
    assert ids == ["1"]
    assert "limit=1" in handler.requests[0]["path"]


def test_uptime_get(server):
    handler, base = server
    handler.routes["GET /api/v1/uptime/monitors/1"] = (
        200,
        envelope({"id": "1", "url": "https://exemplo.com"}),
        "application/json",
    )
    result = client_for(server).uptime.get("1")
    assert result["url"] == "https://exemplo.com"


def test_uptime_update(server):
    handler, base = server
    handler.routes["PUT /api/v1/uptime/monitors/1"] = (200, envelope({"id": "1", "interval_sec": 60}), "application/json")
    result = client_for(server).uptime.update("1", interval_sec=60)
    assert result["interval_sec"] == 60


def test_uptime_delete(server):
    handler, base = server
    handler.routes["DELETE /api/v1/uptime/monitors/1"] = (200, envelope({}), "application/json")
    client_for(server).uptime.delete("1")
    assert handler.last_request["method"] == "DELETE"


def test_uptime_checks(server):
    handler, base = server
    handler.routes["GET /api/v1/uptime/monitors/1/checks"] = (200, envelope([{"status": 200}]), "application/json")
    result = client_for(server).uptime.checks("1", limit=10)
    assert result[0]["status"] == 200
    assert "limit=10" in handler.last_request["path"]


def test_uptime_worker_status(server):
    handler, base = server
    handler.routes["GET /api/v1/uptime/worker/status"] = (200, envelope({"running": True}), "application/json")
    result = client_for(server).uptime.worker_status()
    assert result["running"] is True


def test_uptime_worker_start(server):
    handler, base = server
    handler.routes["POST /api/v1/uptime/worker/start"] = (200, envelope({}), "application/json")
    client_for(server).uptime.worker_start()
    assert handler.last_request["path"] == "/api/v1/uptime/worker/start"


def test_uptime_worker_stop(server):
    handler, base = server
    handler.routes["POST /api/v1/uptime/worker/stop"] = (200, envelope({}), "application/json")
    client_for(server).uptime.worker_stop()
    assert handler.last_request["path"] == "/api/v1/uptime/worker/stop"


# ---- media (binary responses) ----


def test_qrcode_generate_returns_binary_response(server):
    handler, base = server
    handler.routes["GET /api/v1/qrcode"] = (200, b"\x89PNGfakepngbytes", "image/png")
    result = client_for(server).qrcode.generate("hello")
    assert result.content == b"\x89PNGfakepngbytes"
    assert result.content_type == "image/png"


def test_qrcode_pix_returns_binary_response_and_copia_cola(server):
    handler, base = server
    handler.routes["GET /api/v1/qrcode/pix"] = (
        200,
        b"\x89PNGfakepixbytes",
        "image/png",
        {"X-Pix-Copia-Cola": "00020101021126330014br.gov.bcb.pix...6304ABCD"},
    )
    result = client_for(server).qrcode.pix(chave="11999999999", nome="Fulano", cidade="Sao Paulo", valor=10.5)
    assert result.content == b"\x89PNGfakepixbytes"
    assert result.content_type == "image/png"
    # case-insensitive on purpose: HTTP headers are, and the server sends lowercase over HTTP/2
    assert result.headers["x-pix-copia-cola"] == "00020101021126330014br.gov.bcb.pix...6304ABCD"
    assert "chave=11999999999" in handler.last_request["path"]
    assert "valor=10.5" in handler.last_request["path"]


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


def test_imagem_transform(server):
    handler, base = server
    handler.routes["POST /api/v1/imagem/transform"] = (200, b"fakejpegbytes", "image/jpeg")
    result = client_for(server).imagem.transform(url="https://exemplo.com/foto.jpg", resize="800x600")
    assert result.content_type == "image/jpeg"
    assert "resize=800x600" in handler.last_request["path"]


def test_imagem_analyze_requires_exactly_one_source():
    client = AlicerceLabs(api_key="tok")
    try:
        client.imagem.analyze()
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_imagem_analyze(server):
    handler, base = server
    handler.routes["POST /api/v1/imagem/analyze"] = (
        200,
        envelope({"width": 800, "height": 600, "format": "jpeg"}),
        "application/json",
    )
    result = client_for(server).imagem.analyze(url="https://exemplo.com/foto.jpg")
    assert result["width"] == 800


def test_templating_invoice(server):
    handler, base = server
    handler.routes["POST /api/v1/templating/invoice"] = (200, b"%PDF-fake", "application/pdf")
    result = client_for(server).templating.invoice(
        issuer={"name": "Minha Empresa"},
        recipient={"name": "Cliente Exemplo"},
        items=[{"description": "Consultoria", "quantity": 2, "unit_price": 500}],
    )
    assert result.content_type == "application/pdf"


# ---- functions (compute) ----


def test_functions_list(server):
    handler, base = server
    handler.routes["GET /api/v1/functions"] = (
        200,
        envelope({"functions": [{"name": "minha", "size_bytes": 2048}]}),
        "application/json",
    )
    result = client_for(server).functions.list()
    assert result[0]["name"] == "minha"


def test_functions_get(server):
    handler, base = server
    handler.routes["GET /api/v1/functions/minha"] = (200, envelope({"name": "minha", "size_bytes": 2048}), "application/json")
    result = client_for(server).functions.get("minha")
    assert result["size_bytes"] == 2048


def test_functions_deploy(server):
    handler, base = server
    handler.routes["PUT /api/v1/functions/minha"] = (200, envelope({"name": "minha", "size_bytes": 4096}), "application/json")
    result = client_for(server).functions.deploy("minha", b"\x00asm")
    assert result["name"] == "minha"


def test_functions_delete(server):
    handler, base = server
    handler.routes["DELETE /api/v1/functions/minha"] = (200, envelope({}), "application/json")
    client_for(server).functions.delete("minha")
    assert handler.last_request["method"] == "DELETE"


def test_functions_invoke_returns_binary_response(server):
    handler, base = server
    handler.routes["POST /api/v1/functions/echo/invoke"] = (200, b"ola de volta", "text/plain")
    result = client_for(server).functions.invoke("echo", "ola")
    assert result.content == b"ola de volta"


# ---- auth ----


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


def test_auth_login_stores_token_on_client(server):
    handler, base = server
    handler.routes["POST /api/v1/user/login"] = (200, envelope({"token": "login-token"}), "application/json")
    client = client_for(server)
    token = client.auth.login("voce", "senha1234")
    assert token == "login-token"
    assert client.api_key == "login-token"


def test_auth_me(server):
    handler, base = server
    handler.routes["GET /api/v1/user/me"] = (
        200,
        envelope({"id": 1, "username": "voce", "email": "voce@exemplo.com"}),
        "application/json",
    )
    result = client_for(server).auth.me()
    assert result["username"] == "voce"


def test_auth_delete_account(server):
    handler, base = server
    handler.routes["DELETE /api/v1/user/me"] = (200, envelope({}), "application/json")
    client_for(server).auth.delete_account()
    assert handler.last_request["method"] == "DELETE"


# ---- account ----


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


def test_account_change_password(server):
    handler, base = server
    handler.routes["POST /api/v1/account/password"] = (200, envelope({}), "application/json")
    client_for(server).account.change_password("senha-antiga", "senha-nova")
    assert b"senha-nova" in handler.last_request["body"]


def test_account_api_keys_list(server):
    handler, base = server
    handler.routes["GET /api/v1/account/apikeys"] = (200, envelope([{"id": 1, "name": "ci"}]), "application/json")
    result = client_for(server).account.api_keys.list()
    assert result[0]["name"] == "ci"


def test_account_api_keys_create(server):
    handler, base = server
    handler.routes["POST /api/v1/account/apikeys"] = (
        201,
        envelope({"key": "alk_raw", "api_key": {"id": 1, "name": "ci"}}),
        "application/json",
    )
    result = client_for(server).account.api_keys.create("ci")
    assert result["key"] == "alk_raw"


def test_account_api_keys_revoke(server):
    handler, base = server
    handler.routes["DELETE /api/v1/account/apikeys/1"] = (200, envelope({}), "application/json")
    client_for(server).account.api_keys.revoke(1)
    assert handler.last_request["method"] == "DELETE"
