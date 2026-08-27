# alicercelabs (Python)

[![CI](https://github.com/alicercelabs/alicercesdk-python/actions/workflows/ci.yml/badge.svg)](https://github.com/alicercelabs/alicercesdk-python/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/alicercelabs/alicercesdk-python/main/.github/badges/coverage.json)](https://github.com/alicercelabs/alicercesdk-python/actions/workflows/ci.yml)

SDK oficial em Python para a [AlicerceLabs](https://alicercelabs.com.br): IP, CEP, DNS, email, filas, banco de dados edge, execução de WASM e o resto das 16 APIs, todas atrás do mesmo formato de resposta. As de consulta pura (IP, CEP, DNS, email, SSL, confiabilidade, mapas, QR code, imagem, fatura) respondem sem nenhuma credencial: `AlicerceLabs()` sem `api_key` já funciona, numa cota menor. Pra cota maior nessas, ou pra usar as que guardam dado seu (chave-valor, fila, banco edge, funções, cron, uptime, que sempre exigem um token), é só registrar, ver "Sem chave ainda?" abaixo.

```bash
pip install git+https://github.com/alicercelabs/alicercesdk-python
```

## Início rápido

```python
from alicercelabs import AlicerceLabs

client = AlicerceLabs(api_key="alk_...")  # ou um token JWT de login/register

endereco = client.cep.get("01310100")
print(endereco["logradouro"])  # "Avenida Paulista"
```

Sem chave ainda? Nas APIs de consulta pura, `AlicerceLabs()` sem `api_key` já funciona sem mais nada, numa cota menor por IP (100/dia em vez de 1.000/dia). Se quiser a cota maior, ou uma das APIs que guardam dado seu (KV, Queue, EdgeDB, Functions, Cron, UpTime, essas sempre exigem token), registre e já comece a usar o client, o token vem preenchido sozinho:

```python
client = AlicerceLabs()
client.auth.register(username="voce", email="voce@exemplo.com", password="alguma-coisa-forte")
client.cep.get("01310100")  # já autenticado
```

## O que tem aqui

Um atributo por API, todos no mesmo client:

| Atributo | API |
|---|---|
| `client.ip` | IP Intelligence — geo, ASN, cloud, VPN/Tor (`lookup`/`self`/`batch`) |
| `client.cep` | Endereço a partir do CEP |
| `client.cnpj` | Consulta de CNPJ (fonte local + fallback BrasilAPI) |
| `client.cpf` | Validação de CPF e região fiscal |
| `client.feriados` | Feriados nacionais por ano |
| `client.diasuteis` | Contagem de dias úteis num intervalo |
| `client.isbn` | Metadados de livro por ISBN |
| `client.ibge` | Regiões, estados, municípios e classes CNAE |
| `client.bancos` | Lista de bancos (participantes do STR) |
| `client.ncm` | Nomenclatura Comum do Mercosul |
| `client.oms` | CID-10 |
| `client.cambio` | Cotação de câmbio (PTAX) |
| `client.taxas` | Taxas e índices oficiais (Selic, CDI, IPCA, IGP-M) |
| `client.registrobr` | Disponibilidade de domínio .br |
| `client.pix` | Participantes do PIX |
| `client.dns` | Consulta DNS |
| `client.email` | Verificação de email |
| `client.ssl` | Checagem de certificado |
| `client.maps` | Geocodificação e rotas |
| `client.trust` | Score de confiabilidade |
| `client.kv` | Armazenamento chave-valor |
| `client.queue` | Filas FIFO |
| `client.edgedb` | Banco de dados edge (SQLite por cliente) |
| `client.cron` | Jobs agendados |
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
```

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

**Functions** (WASM, qualquer linguagem que compile pra WASI, incluindo Go puro):

```python
with open("minha_funcao.wasm", "rb") as f:
    client.functions.deploy("minha", f.read())

resposta = client.functions.invoke("minha", "algum corpo")
print(resposta.content.decode())
```

## Erros

Toda chamada com falha levanta uma exceção tipada por status HTTP. Todas herdam de `AlicerceLabsError`:

```python
from alicercelabs import AlicerceLabsError, NotFoundError, RateLimitError

try:
    client.kv.get("chave-que-nao-existe")
except NotFoundError:
    print("não achou")
except RateLimitError as e:
    print(f"espera {e.retry_after}s")
except AlicerceLabsError as e:
    print(f"erro {e.status_code}: {e.message}")
```

| Exceção | Status |
|---|---|
| `ValidationError` | 400 |
| `AuthenticationError` | 401 |
| `NotFoundError` | 404 |
| `RateLimitError` | 429 (tem `.retry_after`, em segundos) |
| `ServiceUnavailableError` | 503 |
| `ServerError` | qualquer outro 5xx |

## Configuração avançada

```python
client = AlicerceLabs(
    api_key="alk_...",
    api_base="https://api.alicercelabs.com.br",      # padrão
    account_base="https://app.alicercelabs.com.br",  # padrão, usado só por client.account.*
    timeout=30,
)
```

`account_base` existe separado de `api_base` porque API keys e analytics de uso vivem no backend do painel, não no host das APIs de produto. Não precisa pensar nisso no dia a dia, o SDK já manda cada chamada pro host certo.

## Desenvolvimento

```bash
pip install -e ".[dev]"
pytest                    # unitários (~96% de cobertura de linhas)
pytest --cov=alicercelabs --cov-report=term-missing
```

Os testes sobem um servidor HTTP real (`http.server`, numa thread, não um mock) e batem nele, um teste por método de API. É o mesmo servidor que a suíte usa pra validar autenticação, encoding de query params e mapeamento de erro.

### Testes de integração

`tests/test_integration.py` bate numa instância real da AlicerceLabs (produção por padrão), usando a mesma API pública que qualquer chamador usaria. Ele registra uma conta descartável de verdade, cria e apaga recursos de verdade (chaves KV, uma fila, um Edge DB, um job de cron, um monitor de uptime, uma função, uma API key) e no fim apaga a própria conta. Por isso é opt-in em dois níveis: a marca `integration` (excluída por padrão via `addopts` do `pytest.ini`) e a variável `ALICERCELABS_INTEGRATION`:

```bash
ALICERCELABS_INTEGRATION=1 pytest -m integration -v
```

`ALICERCELABS_API_BASE`/`ALICERCELABS_ACCOUNT_BASE` apontam pra uma instância self-hosted em vez de produção, se for o caso. No CI, esse workflow (`integration.yml`) só roda manualmente (`workflow_dispatch`), nunca em todo push.

Não testado de propósito: `cron.worker_start`/`worker_stop` e `uptime.worker_start`/`worker_stop`. Esses controlam um daemon compartilhado por toda a instância, não algo isolado à conta de teste, então pará-lo aqui afetaria usuários de verdade. `worker_status` (só leitura) é testado no lugar deles.

## Licença

MIT
