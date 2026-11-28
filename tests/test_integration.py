"""Real integration test: talks to an actual running AlicerceLabs
instance (production by default) over the network, using the public SDK
exactly as a real caller would. Opt-in on two levels — the ``integration``
marker (excluded by default via pytest.ini's ``addopts``) and the
ALICERCELABS_INTEGRATION env var — because it registers and deletes a
real throwaway account, creates and deletes real resources (KV keys, a
queue, an Edge DB, two deployed functions, a cron job that runs one of
them, an uptime monitor, an API key), and makes real outbound calls the
unit suite has no business making.

    ALICERCELABS_INTEGRATION=1 pytest -m integration -v

Override ALICERCELABS_API_BASE / ALICERCELABS_ACCOUNT_BASE to point at a
self-hosted instance instead of production.

Deliberately NOT covered: cron.worker_start/worker_stop and
uptime.worker_start/worker_stop. Those control a daemon shared by every
account on the instance, not something scoped to the test account —
stopping it here would affect real users. worker_status (read-only) is
covered instead.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import tempfile
import time

import pytest

from alicercelabs import AlicerceLabs

CRON_FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "cronjob", "cronjob.wasm")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("ALICERCELABS_INTEGRATION"),
        reason="set ALICERCELABS_INTEGRATION=1 to run against a real AlicerceLabs instance",
    ),
]


def _build_echo_wasm() -> bytes | None:
    """Compiles a tiny WASI guest that echoes the request body back, so
    functions.invoke has something real to call. Returns None (the
    caller skips that one assertion, not the whole suite) if `go` isn't
    on PATH — this suite is opt-in and network-bound anyway, so expecting
    a Go toolchain for its one WASM fixture is reasonable, but a missing
    one shouldn't turn into a confusing failure."""
    if shutil.which("go") is None:
        return None

    src = """package main

import (
	"encoding/json"
	"io"
	"os"
)

type req struct {
	Body string `json:"body"`
}
type resp struct {
	Status int    `json:"status"`
	Body   string `json:"body"`
}

func main() {
	data, _ := io.ReadAll(os.Stdin)
	var r req
	json.Unmarshal(data, &r)
	out, _ := json.Marshal(resp{Status: 200, Body: "eco: " + r.Body})
	os.Stdout.Write(out)
}
"""
    with tempfile.TemporaryDirectory() as tmp:
        src_path = os.path.join(tmp, "main.go")
        wasm_path = os.path.join(tmp, "echo.wasm")
        with open(src_path, "w") as f:
            f.write(src)
        env = {**os.environ, "GOOS": "wasip1", "GOARCH": "wasm"}
        subprocess.run(["go", "build", "-o", wasm_path, src_path], env=env, check=True)
        with open(wasm_path, "rb") as f:
            return f.read()


@pytest.fixture(scope="module")
def client():
    api_base = os.environ.get("ALICERCELABS_API_BASE", "https://api.alicercelabs.com.br")
    account_base = os.environ.get("ALICERCELABS_ACCOUNT_BASE", "https://app.alicercelabs.com.br")

    suffix = f"{int(time.time())}{random.randint(0, 999)}"
    username = f"sdk-py-it-{suffix}"
    email = f"{username}@mailinator.com"
    password = f"Senha-Forte-{suffix}!"

    c = AlicerceLabs(api_base=api_base, account_base=account_base)
    c.auth.register(username, email, password)
    c._test_suffix = suffix  # type: ignore[attr-defined]
    c._test_password = password  # type: ignore[attr-defined]
    c._test_email = email  # type: ignore[attr-defined]
    c._test_username = username  # type: ignore[attr-defined]
    yield c
    c.auth.delete_account()


def test_auth(client):
    me = client.auth.me()
    assert me["username"] == client._test_username


def test_ip(client):
    client.ip.lookup("8.8.8.8")
    client.ip.self()


def test_cep(client):
    endereco = client.cep.get("01310100")
    # municipio (not "cidade") is the field the API actually returns —
    # asserting on it here is what caught the wrong field name before
    # this suite existed.
    assert endereco["municipio"] == "São Paulo"

    client.cep.search("SP", "São Paulo", "Avenida Paulista")
    client.cep.cities("SP")
    client.cep.neighborhoods("SP", "São Paulo")
    # Same pair as the CEP docs page's own ?rota=true example — known to
    # geocode on both ends.
    client.cep.distance("01310100", "20040020")

    bulk = client.cep.bulk(["01310100"])
    assert bulk[0]["endereco"]["municipio"] == "São Paulo"


def test_dns(client):
    client.dns.lookup("alicercelabs.com.br")


def test_email(client):
    client.email.verify(client._test_email)


def test_ssl(client):
    client.ssl.check("alicercelabs.com.br")


def test_maps(client):
    client.maps.geocode("Avenida Paulista, 1000, São Paulo")
    client.maps.reverse(-23.5613, -46.6558)
    client.maps.route("-23.5613,-46.6558", "-23.5505,-46.6333")


def test_trust(client):
    client.trust.check("alicercelabs.com.br")


def test_kv(client):
    key = f"sdk-integration-{client._test_suffix}"
    client.kv.put(key, "valor-de-teste", ttl_seconds=300)
    try:
        assert client.kv.get(key) == "valor-de-teste"
        client.kv.list()
    finally:
        client.kv.delete(key)


def test_queue(client):
    name = f"sdk-integration-{client._test_suffix}"
    try:
        client.queue.push(name, "mensagem de teste")
        client.queue.stats(name)
        assert client.queue.pull(name) == "mensagem de teste"
    finally:
        client.queue.delete(name)


def test_edgedb(client):
    name = f"sdk-integration-{client._test_suffix}"
    try:
        client.edgedb.query(name, "CREATE TABLE t (id INTEGER PRIMARY KEY, nome TEXT)")
        client.edgedb.query(name, "INSERT INTO t (nome) VALUES (?)", ["Fulano"])
        result = client.edgedb.query(name, "SELECT * FROM t")
        assert len(result["rows"]) == 1
        client.edgedb.list()
    finally:
        client.edgedb.delete(name)


def test_cron(client):
    # Cron jobs run a WASM function the same account already published,
    # so the job needs a real function behind it. The fixture is committed
    # prebuilt (see tests/fixtures/cronjob/main.go for how to rebuild it),
    # since Python can't compile Go and this test shouldn't need a Go
    # toolchain.
    with open(CRON_FIXTURE, "rb") as f:
        wasm = f.read()

    name = f"sdk-integration-cron-{client._test_suffix}"
    client.functions.deploy(name, wasm)
    job_id = None
    try:
        job = client.cron.create(
            name=name,
            schedule="0 0 1 1 *",
            image_source=name,
            command="--dry-run",
            timeout_sec=30,
        )
        job_id = str(job["id"])
        assert job["image_type"] == "function"
        assert job["image_source"] == name

        client.cron.list()
        assert any(str(j["id"]) == job_id for j in client.cron.iter_all())
        client.cron.get(job_id)
        # Update is PUT semantics (whole-resource replace), not a
        # partial patch: every required field has to be present.
        updated = client.cron.update(
            job_id,
            name=name,
            schedule="0 0 2 1 *",
            image_type="function",
            image_source=name,
            command="--dry-run",
            timeout_sec=30,
        )
        assert updated["schedule"] == "0 0 2 1 *"
        # Not calling trigger(): the run result only shows up in the
        # panel's run history, which the SDK doesn't read, so there would
        # be nothing to assert on.
        client.cron.worker_status()
    finally:
        if job_id is not None:
            client.cron.delete(job_id)
        client.functions.delete(name)


def test_uptime(client):
    monitor = client.uptime.create("https://alicercelabs.com.br", name=f"sdk-integration-{client._test_suffix}")
    monitor_id = str(monitor["id"])
    try:
        client.uptime.list()
        client.uptime.get(monitor_id)
        # Same PUT-is-whole-resource-replace deal as cron.update.
        client.uptime.update(
            monitor_id,
            name=f"sdk-integration-{client._test_suffix}",
            url="https://alicercelabs.com.br",
            interval_sec=300,
        )
        client.uptime.checks(monitor_id)
        client.uptime.worker_status()
    finally:
        client.uptime.delete(monitor_id)


def test_qrcode(client):
    result = client.qrcode.generate("https://alicercelabs.com.br", size=256)
    assert len(result.content) > 0

    pix = client.qrcode.pix(chave="11999999999", nome="Fulano", cidade="Sao Paulo", valor=10.5)
    assert len(pix.content) > 0
    assert "br.gov.bcb.pix" in pix.headers["x-pix-copia-cola"]


def test_imagem(client):
    # Reuse a freshly generated QR code instead of depending on an
    # external image URL staying up — self-contained and just as real.
    png = client.qrcode.generate("https://alicercelabs.com.br", size=256).content
    client.imagem.transform(image=png, grayscale=True)
    client.imagem.analyze(image=png)


def test_templating(client):
    result = client.templating.invoice(
        issuer={"name": "SDK Integration Test"},
        recipient={"name": "Cliente Exemplo"},
        items=[{"description": "Teste", "quantity": 1, "unit_price": 1}],
    )
    assert result.content_type == "application/pdf"


def test_functions(client):
    wasm = _build_echo_wasm()
    if wasm is None:
        pytest.skip("go toolchain not on PATH, can't build the WASI test fixture")

    name = f"sdk-integration-{client._test_suffix}"
    try:
        client.functions.deploy(name, wasm)
        client.functions.list()
        client.functions.get(name)
        result = client.functions.invoke(name, "ola")
        assert result.content == b"eco: ola"
    finally:
        client.functions.delete(name)


def test_account(client):
    created = client.account.api_keys.create(f"sdk-integration-{client._test_suffix}")
    try:
        client.account.api_keys.list()
        client.account.usage(days=7)
        client.account.change_password(client._test_password, client._test_password + "-novo")
    finally:
        client.account.api_keys.revoke(created["api_key"]["id"])
