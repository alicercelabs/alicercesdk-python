# Changelog

Versões seguem [semver](https://semver.org/lang/pt-BR/). Enquanto for 0.x, versão menor pode quebrar compatibilidade, e quando quebrar fica escrito aqui. A tag de cada versão é `vX.Y.Z`, e é ela que vai no `pip install git+https://github.com/alicercelabs/alicercesdk-python@vX.Y.Z`.

## Não lançado

- `cnpj.get()` aceita CNPJ alfanumérico (IN RFB 2.229/2024). Só a pontuação sai antes da chamada, as letras vão pra API validar.
- `diasuteis.count(..., facultativos=False)` conta Carnaval e Corpus Christi como dia útil.
- Docstrings de `feriados.list()` e `registrobr.get()` atualizadas: feriado só aparece a partir do ano da lei, campo `categoria`, e Registro BR só aceita `.br`, com `motivos` quando o domínio não pode ser registrado.

## 0.2.0

Quebra compatibilidade:

- `cron.create()` e `cron.update()` agora têm `name`, `schedule` e `image_source` obrigatórios, e `image_type` padrão `"function"`. O job roda uma função WASM publicada pela mesma conta. Job com Docker (`"image"`/`"git"`) a API não aceita mais.
- `cnpj.get()` tira `.`, `/`, `-` e espaço antes de chamar a API. Com a `/` no path o CNPJ formatado nunca funcionou.
- Todo parâmetro de path vai escapado. Uma chave de KV com `?`, `#`, `/` ou `%` passa a ser lida, gravada e apagada como ela mesma, em vez de cair em outra URL.

Novo:

- APIs: CNPJ, CPF, Feriados, Dias Úteis, ISBN, IBGE, Bancos, NCM, OMS, Câmbio, Taxas, Registro BR e PIX. `qrcode.pix()` e `ip.batch()`.
- Exceções `QuotaExceededError` (413, cota de armazenamento do KV e da Queue), `ForbiddenError` (403), `APIConnectionError` e `APITimeoutError`, todas herdando de `AlicerceLabsError`. Corpo 2xx que não é JSON também levanta `AlicerceLabsError`.
- `retry_after` em toda exceção, preenchido sempre que a resposta trouxe `Retry-After`, inclusive no 503 das rotas caras.
- Retry com backoff e jitter (`max_retries`, `max_retry_wait`): erro de conexão e 502/503/504 em GET/PUT/DELETE, e 429 em qualquer método, sem nunca esperar mais que `max_retry_wait`.
- `User-Agent: alicercelabs-python/<versão> ...`, com sufixo opcional via `user_agent=`.
- `edgedb.query()` sempre devolve `truncated` nas leituras, `rows=[]` quando a consulta não acha nada e zeros nas escritas sem efeito.
- Paginação em `cron.list()`/`uptime.list()` (`limit`, `offset`), geradores `cron.iter_all()`/`uptime.iter_all()` e `limit` em `uptime.checks()`.
- `ncm.list()`, `oms.list()` e `ip.self_ip()`.
- `py.typed`, então o mypy passa a ler as anotações do pacote.

Corrigido:

- `auth.login()` usa a `session` do client (proxy, TLS, adapters), em vez de `requests` direto.
- Docstrings e README atualizados pro Cron com WASM, pras cotas do KV e da Queue, pro sandbox e pro teto de resultado do EdgeDB, pro limite de stdout do Functions e pro teto de 40 MP da Imagem.
- README recomenda API key como credencial, e deixa `auth.register()`/`login()` como fluxo secundário.

## 0.1.0

Primeira versão, instalável só pelo git.
