# alicercelabs (Python)

SDK oficial em Python para a [AlicerceLabs](https://alicercelabs.com.br) — infra básica de API pra quem constrói no Brasil (IP, CEP, DNS, email, filas, banco de dados edge, execução de WASM e mais, todas atrás de uma autenticação e um formato de resposta só).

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

Ainda não tem uma chave? Registre e já comece a usar o client — o token vem preenchido sozinho:

```python
client = AlicerceLabs()
client.auth.register(username="voce", email="voce@exemplo.com", password="alguma-coisa-forte")
client.cep.get("01310100")  # já autenticado
```

## O que tem aqui

Um atributo por API, todos no mesmo client:

| Atributo | API |
|---|---|
| `client.ip` | Geolocalização de IP |
| `client.cep` | Endereço a partir do CEP |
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

Documentação completa de cada API, com todos os parâmetros: [alicercelabs.com.br](https://alicercelabs.com.br).

## Exemplos

**Ver seus próprios dados de conta e uso** (o que motivou a pergunta "dá pra ver analytics próprio?" — dá):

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
print(nova["key"])  # só aparece aqui — salve agora

for k in client.account.api_keys.list():
    print(k["name"], k["active"])
```

**KV, Queue, Edge DB** (as três APIs de dado):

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

**Endpoints que devolvem arquivo** (QRCode, Imagem, Templating, Functions `invoke`) devolvem um `BinaryResponse`:

```python
qr = client.qrcode.generate("https://alicercelabs.com.br", size=512)
qr.save("qrcode.png")

fatura = client.templating.invoice(
    issuer={"name": "Minha Empresa"},
    recipient={"name": "Cliente Exemplo"},
    items=[{"description": "Consultoria", "quantity": 2, "unit_price": 500}],
)
fatura.save("fatura.pdf")
```

**Functions** (WASM, qualquer linguagem que compile pra WASI — incluindo Go puro):

```python
with open("minha_funcao.wasm", "rb") as f:
    client.functions.deploy("minha", f.read())

resposta = client.functions.invoke("minha", "algum corpo")
print(resposta.content.decode())
```

## Erros

Toda chamada com falha levanta uma exceção tipada por status HTTP — todas herdam de `AlicerceLabsError`:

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
    account_base="https://app.alicercelabs.com.br",  # padrão — usado só por client.account.*
    timeout=30,
)
```

## Desenvolvimento

```bash
pip install -e ".[dev]"
pytest
```

## Licença

MIT
