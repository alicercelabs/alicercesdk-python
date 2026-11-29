# alicercelabs (Python)

[![CI](https://github.com/alicercelabs/alicercesdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/alicercelabs/alicercesdk-python/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/alicercelabs/alicercesdk-python/main/.github/badges/coverage.json)](https://github.com/alicercelabs/alicercesdk-python/actions/workflows/ci.yml)

SDK oficial em Python para a [AlicerceLabs](https://alicercelabs.com.br). Cobre todas as APIs da plataforma: as de consulta (IP, CEP, CNPJ, CPF, DNS, email, SSL, feriados, câmbio, IBGE, QR code, imagem, fatura e o resto) e as que guardam dado seu (KV, filas, banco edge, funções WASM, cron, uptime), todas atrás do mesmo formato de resposta.

As de consulta respondem sem credencial nenhuma: `AlicerceLabs()` sem `api_key` já funciona, numa cota menor. KV, Queue, EdgeDB, Functions, Cron e UpTime sempre exigem uma API key.

Requer Python 3.9 ou mais novo.

```bash
pip install git+https://github.com/alicercelabs/alicercesdk-python
```

O pacote ainda não está no PyPI. Até sair a primeira versão publicada, instale pelo git como acima, e não pelo `pip install alicercelabs`.

## Início rápido

Gere uma API key no [painel](https://app.alicercelabs.com.br) e passe pro client:

```python
from alicercelabs import AlicerceLabs

client = AlicerceLabs(api_key="alk_...")

endereco = client.cep.get("01310100")
print(endereco["municipio"])  # "São Paulo"
```

Sem chave, as APIs de consulta respondem numa cota por IP (100/dia em vez de 1.000/dia):

```python
client = AlicerceLabs()
client.cep.get("01310100")
```

Dá pra criar a conta direto pelo SDK também. `register()` e `login()` guardam um JWT no client, que expira. Pra uso contínuo, crie uma API key logo em seguida e passe a usar ela:

```python
client = AlicerceLabs()
client.auth.register(username="voce", email="voce@exemplo.com", password="alguma-coisa-forte")
chave = client.account.api_keys.create("meu-servico")
print(chave["key"])  # só aparece aqui, salve agora
```

## O que tem aqui

Um atributo por API, todos no mesmo client:

| Atributo | API |
|---|---|
| `client.ip` | IP Intelligence: geo, ASN, cloud, VPN/Tor (`lookup`/`self`/`self_ip`/`batch`) |
| `client.cep` | Endereço a partir do CEP |
| `client.cnpj` | Consulta de CNPJ |
| `client.cpf` | Validação de CPF e região fiscal |
| `client.feriados` | Feriados nacionais por ano |
| `client.diasuteis` | Contagem de dias úteis num intervalo |
| `client.isbn` | Metadados de livro por ISBN |
| `client.ibge` | Regiões, estados, municípios e classes CNAE |
| `client.bancos` | Lista de bancos (participantes do STR) |
| `client.ncm` | Nomenclatura Comum do Mercosul (`get`/`list`) |
| `client.oms` | CID-10 (`cid10`/`list`) |
| `client.cambio` | Cotação de câmbio (PTAX) |
| `client.taxas` | Taxas e índices oficiais (Selic, CDI, IPCA, IGP-M) |
| `client.registrobr` | Disponibilidade de domínio .br |
| `client.pix` | Participantes do PIX |
| `client.dns` | Consulta DNS |
| `client.email` | Verificação de email |
| `client.ssl` | Checagem de certificado |
| `client.maps` | Geocodificação e rotas. O `reverse` é o equivalente do Geolocation da BrasilAPI |
| `client.trust` | Score de confiabilidade |
| `client.kv` | Armazenamento chave-valor |
| `client.queue` | Filas FIFO |
| `client.edgedb` | Banco de dados edge (SQLite por cliente) |
| `client.cron` | Jobs agendados que rodam uma função WASM sua |
| `client.uptime` | Monitoramento de uptime |
| `client.qrcode` | Gerador de QR Code |
| `client.imagem` | Transformação de imagem |
| `client.templating` | Geração de fatura em PDF |
| `client.functions` | Execução de WASM |
| `client.auth` | Registro, login, perfil |
| `client.account` | Suas próprias API keys e analytics de uso |

Cada parâmetro e cada campo de resposta está documentado em [alicercelabs.com.br](https://alicercelabs.com.br).

## Exemplos

**Ver seus próprios dados de conta e uso:**

```python
me = client.auth.me()
print(me["username"], me["email"])

uso = client.account.usage(days=7)
for linha in uso:
    print(linha["api"], linha["operation"], linha["request_count"])
```

**Gerenciar API keys:**

```python
nova = client.account.api_keys.create("ci-pipeline")
print(nova["key"])  # só aparece aqui, salve agora

for k in client.account.api_keys.list():
    print(k["name"], k["active"])
```

**KV, Queue, Edge DB:**

```python
client.kv.put("tema", "escuro", ttl_seconds=3600)
client.kv.get("tema")  # "escuro"

client.queue.push("pedidos", "pedido-123")
client.queue.pull("pedidos", wait=3)  # long-poll de até 3s

client.edgedb.query("meubanco", "CREATE TABLE t (id INTEGER PRIMARY KEY, nome TEXT)")
client.edgedb.query("meubanco", "INSERT INTO t (nome) VALUES (?)", ["Fulano"])
resultado = client.edgedb.query("meubanco", "SELECT * FROM t")
print(resultado["rows"])
if resultado["truncated"]:
    print("passou do teto de 1000 linhas / 4 MB, pagine com LIMIT/OFFSET")
```

Os limites por conta, com os valores padrão:

- KV: 1000 chaves, 64 KB por valor e 32 MB somando todas as chaves e valores. A chave `__keys__` é reservada.
- Queue: 100 filas, 64 MB somando todas, 10.000 mensagens por fila e 256 KB por mensagem.
- EdgeDB: o resultado de uma query volta com no máximo 1000 linhas e 4 MB. Se cortou, `truncated` vem `True`. `ATTACH`, `DETACH`, `VACUUM`, objeto `TEMP` e quase todo `PRAGMA` (só os de introspecção, tipo `table_info` e `index_list`, passam) dão `ValidationError`.

Estourar a cota de armazenamento do KV ou da Queue (ou o limite de filas) levanta `QuotaExceededError`. Aí não adianta tentar de novo, tem que apagar alguma coisa antes.

**Endpoints que devolvem arquivo** (QRCode, Imagem, Templating, Functions `invoke`) devolvem um `BinaryResponse`, não o envelope JSON de sempre:

```python
qr = client.qrcode.generate("https://alicercelabs.com.br", size=512)
qr.save("qrcode.png")

pix = client.qrcode.pix(chave="11999999999", nome="Fulano de Tal", cidade="Sao Paulo", valor=10.50)
pix.save("pix.png")
print(pix.headers["x-pix-copia-cola"])  # o mesmo payload em texto, pro "copia e cola"

fatura = client.templating.invoice(
    issuer={"name": "Minha Empresa"},
    recipient={"name": "Cliente Exemplo"},
    items=[{"description": "Consultoria", "quantity": 2, "unit_price": 500}],
)
fatura.save("fatura.pdf")
```

A Imagem recusa com `ValidationError` qualquer imagem acima de 40 megapixels.

**Functions** (WASM, qualquer linguagem que compile pra WASI, incluindo Go puro com `GOOS=wasip1 GOARCH=wasm go build`):

```python
with open("minha_funcao.wasm", "rb") as f:
    client.functions.deploy("minha", f.read())

resposta = client.functions.invoke("minha", "algum corpo")
print(resposta.content.decode())
```

A função que sai com código diferente de 0, devolve um envelope inválido ou escreve mais de 1 MB no stdout faz o `invoke` levantar `ServerError` (500).

**Cron:**

O job roda uma função que você já publicou com `client.functions.deploy()`. `image_source` é o nome dessa função e `image_type` é sempre `"function"`, que já é o padrão. Job com contêiner Docker (`"image"` ou `"git"`) não existe mais e a API devolve `ValidationError`.

```python
with open("relatorio.wasm", "rb") as f:
    client.functions.deploy("relatorio-diario", f.read())

job = client.cron.create(
    name="relatório diário",
    schedule="0 9 * * 1-5",
    image_source="relatorio-diario",
    command="--formato csv",       # vira os.Args[1:] da função
    env_vars={"TOKEN": "..."},     # vira o ambiente WASI da função
    memory_limit="64m",            # teto 256m
    timeout_sec=120,               # teto 900
)

client.cron.trigger(job["id"])  # roda agora, fora do horário
```

A função recebe no stdin `{"job_id", "job_name", "scheduled_at"}` e conta como sucesso se sair com código 0. Não tem filesystem nem socket: HTTP(S) de saída vai pela função de host `alicerce.http_request`, só pra IP público nas portas 80 e 443. O ABI e um exemplo em Go estão na [página do Cron](https://alicercelabs.com.br/apis/cron). São no máximo 20 jobs ativos por conta, e `cpu_limit` é aceito mas ignorado.

`update()` é PUT: substitui o job inteiro, então passe todos os campos, não só o que mudou.

**Paginação:**

`cron.list()` e `uptime.list()` devolvem uma página (50 por padrão, `limit` até 200, `offset` pra andar). Pra percorrer tudo sem se preocupar com isso, use o gerador:

```python
for job in client.cron.iter_all():
    print(job["name"], job["next_run_at"])
```

`uptime.checks(monitor_id, limit=200)` devolve as verificações mais recentes. A API não tem `offset` nesse endpoint.

## Erros

Toda chamada com falha levanta uma exceção tipada. Todas herdam de `AlicerceLabsError`, inclusive as de rede, então um `except AlicerceLabsError` pega tudo:

```python
from alicercelabs import AlicerceLabsError, NotFoundError, QuotaExceededError, RateLimitError

try:
    client.kv.get("chave-que-nao-existe")
except NotFoundError:
    print("não achou")
except QuotaExceededError:
    print("cota de armazenamento cheia, apague alguma coisa")
except RateLimitError as e:
    print(f"espera {e.retry_after}s")
except AlicerceLabsError as e:
    print(f"erro {e.status_code}: {e.message}")
```

| Exceção | Quando |
|---|---|
| `ValidationError` | 400 |
| `AuthenticationError` | 401 |
| `ForbiddenError` | 403 (por exemplo `cron.worker_start()` sem ser admin) |
| `NotFoundError` | 404 |
| `QuotaExceededError` | 413, cota de armazenamento do KV ou da Queue |
| `RateLimitError` | 429 |
| `ServiceUnavailableError` | 503 |
| `ServerError` | qualquer outro 5xx |
| `APIConnectionError` | não chegou resposta HTTP: DNS, conexão recusada, TLS |
| `APITimeoutError` | passou do `timeout` (herda de `APIConnectionError`) |

`retry_after` vem preenchido, em segundos, sempre que a resposta trouxe `Retry-After`. Isso acontece em todo 429 e também no 503 das rotas caras (Imagem, Functions, EdgeDB query, criação e disparo de Cron, verificação de email, fatura, Maps, distância de CEP) quando o backend não consegue contar o uso e prefere recusar.

### Retry

O SDK tenta de novo sozinho, com backoff exponencial e jitter, em dois casos:

- erro de conexão, timeout, 502, 503 ou 504 em GET, PUT e DELETE. POST não, porque pode já ter sido aplicado.
- 429 em qualquer método, porque a API recusa antes de fazer qualquer coisa.

Se o `Retry-After` pedir mais que `max_retry_wait` (5 s por padrão), o SDK não espera: levanta a exceção na hora com `retry_after` preenchido, e você decide. Na prática o 429 da cota horária ou diária sempre cai nesse caso.

## Configuração avançada

```python
client = AlicerceLabs(
    api_key="alk_...",
    api_base="https://api.alicercelabs.com.br",      # padrão
    account_base="https://app.alicercelabs.com.br",  # padrão, usado só por client.account.*
    timeout=30,                                      # segundos, por tentativa
    max_retries=2,                                   # 0 desliga o retry
    max_retry_wait=5,                                # maior espera aceita antes de tentar de novo
    user_agent="meuapp/1.2",                         # vai no fim do User-Agent do SDK
    session=requests.Session(),                      # proxy, TLS próprio, adapters
)
```

`account_base` existe separado de `api_base` porque API keys e analytics de uso vivem no backend do painel, não no host das APIs de produto. O SDK já manda cada chamada pro host certo.

Toda requisição sai com `User-Agent: alicercelabs-python/<versão> (python/<versão>; <sistema>)`. Parâmetro de path (chave do KV, nome de fila, domínio etc.) vai escapado, então `kv.delete("cache#1")` apaga `cache#1`, e não `cache`.

## Versões e compatibilidade

| | |
|---|---|
| SDK | 0.2.0, o que mudou em cada versão está no [CHANGELOG](CHANGELOG.md) |
| Python | 3.9 a 3.13 (o CI roda as cinco) |
| API | `/api/v1` |

Enquanto o SDK estiver em 0.x, versão menor pode quebrar compatibilidade, e o que quebra fica escrito no CHANGELOG. Cada versão é uma tag `vX.Y.Z`; pra fixar uma, `pip install git+https://github.com/alicercelabs/alicercesdk-python@vX.Y.Z`.

## Desenvolvimento

```bash
pip install -e ".[dev]"
pytest
pytest --cov=alicercelabs --cov-report=term-missing
```

Os testes sobem um servidor HTTP real (`http.server`, numa thread, não um mock) e batem nele, um teste por método de API. É o mesmo servidor que a suíte usa pra validar autenticação, encoding de query params, mapeamento de erro e retry. A suíte inteira roda em poucos segundos.

### Testes de integração

`tests/test_integration.py` bate numa instância real da AlicerceLabs (produção por padrão), usando a mesma API pública que qualquer chamador usaria. Ele registra uma conta descartável de verdade, cria e apaga recursos de verdade (chaves KV, uma fila, um Edge DB, duas funções, um job de cron rodando uma delas, um monitor de uptime, uma API key) e no fim apaga a própria conta. Por isso é opt-in em dois níveis: a marca `integration` (excluída por padrão via `addopts` do `pytest.ini`) e a variável `ALICERCELABS_INTEGRATION`:

```bash
ALICERCELABS_INTEGRATION=1 pytest -m integration -v
```

`ALICERCELABS_API_BASE`/`ALICERCELABS_ACCOUNT_BASE` apontam pra uma instância self-hosted em vez de produção, se for o caso. No CI, esse workflow (`integration.yml`) só roda manualmente (`workflow_dispatch`), nunca em todo push.

O teste do Cron publica `tests/fixtures/cronjob/cronjob.wasm` como função antes de criar o job. O `.wasm` fica versionado porque o Python não compila Go. O fonte está do lado, em `main.go`, com o comando pra gerar de novo. O teste de Functions ainda compila o próprio guest na hora e pula se não tiver `go` no PATH.

Não testado de propósito: `cron.worker_start`/`worker_stop` e `uptime.worker_start`/`worker_stop`. Esses controlam um daemon compartilhado por toda a instância, só admin pode chamar, e parar ele afetaria usuários de verdade. `worker_status` (só leitura) é testado no lugar deles.

## Licença

MIT
