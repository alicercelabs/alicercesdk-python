"""Official Python SDK for AlicerceLabs (https://alicercelabs.com.br).

    from alicercelabs import AlicerceLabs

    client = AlicerceLabs(api_key="alk_...")  # API key from the panel
    address = client.cep.get("01310100")
    print(address["logradouro"])  # "Avenida Paulista"

Every product API is available as an attribute on the client — ``client.ip``,
``client.cep``, ``client.cnpj``, ``client.cpf``, ``client.feriados``,
``client.diasuteis``, ``client.isbn``, ``client.ibge``, ``client.bancos``,
``client.ncm``, ``client.oms``, ``client.cambio``, ``client.taxas``,
``client.registrobr``, ``client.pix``, ``client.dns``, ``client.email``,
``client.cron``, ``client.qrcode``, ``client.ssl``, ``client.kv``,
``client.uptime``, ``client.imagem``, ``client.maps``, ``client.queue``,
``client.templating``, ``client.edgedb``, ``client.functions``,
``client.trust``, plus account management under ``client.auth``
(register/login/profile) and ``client.account`` (API keys, usage
analytics).

The lookup APIs also answer without any credential, on a smaller quota.
``client.auth.register(...)``/``login(...)`` store a JWT on the client,
which expires; ``client.account.api_keys.create(...)`` gives a key that
doesn't.
"""

from __future__ import annotations

from ._client import BaseClient, BinaryResponse
from ._exceptions import (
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
)
from ._version import __version__
from .resources.account import Account, Auth
from .resources.compute import Functions
from .resources.jobs import Cron, UpTime
from .resources.lookups import (
    CEP,
    CNPJ,
    CPF,
    DNS,
    IBGE,
    IP,
    ISBN,
    NCM,
    OMS,
    PIX,
    SSL,
    Bancos,
    Cambio,
    DiasUteis,
    Email,
    Feriados,
    Maps,
    RegistroBR,
    Taxas,
    Trust,
)
from .resources.media import Imagem, QRCode, Templating
from .resources.storage import KV, EdgeDB, Queue

__all__ = [
    "__version__",
    "AlicerceLabs",
    "BinaryResponse",
    "AlicerceLabsError",
    "APIConnectionError",
    "APITimeoutError",
    "AuthenticationError",
    "ForbiddenError",
    "NotFoundError",
    "QuotaExceededError",
    "RateLimitError",
    "ServiceUnavailableError",
    "ServerError",
    "ValidationError",
]


class AlicerceLabs(BaseClient):
    """The SDK entry point. One instance holds your credentials and HTTP
    session; every API is a namespaced attribute on it.

    Args:
        api_key: An API key (``alk_...``, created in the panel or with
            ``client.account.api_keys.create()``). A JWT from
            login/register also works, but expires. Optional: the lookup
            APIs answer without one, on a smaller quota.
        api_base: Override the product API host, defaults to
            ``https://api.alicercelabs.com.br``. Only needed for local
            development against a self-hosted instance.
        account_base: Override the panel/account API host, defaults to
            ``https://app.alicercelabs.com.br``.
        timeout: Request timeout in seconds, applied to every attempt.
        session: A ``requests.Session`` to reuse (proxies, custom TLS,
            adapters). Every call goes through it, login included.
        max_retries: Extra attempts after a connection error or a
            502/503/504 on GET/PUT/DELETE, and after a 429 on any method.
            Defaults to 2; ``0`` turns retries off.
        max_retry_wait: Longest wait, in seconds, before a retry. A
            ``Retry-After`` above this isn't waited out: the error is
            raised with ``retry_after`` set. Defaults to 5.
        user_agent: Appended to the SDK's own ``User-Agent``
            (``alicercelabs-python/<version> ...``), e.g. ``"meuapp/1.2"``.
    """

    def __init__(self, api_key: str | None = None, **kwargs) -> None:
        super().__init__(api_key, **kwargs)

        self.ip = IP(self)
        self.cep = CEP(self)
        self.cnpj = CNPJ(self)
        self.cpf = CPF(self)
        self.feriados = Feriados(self)
        self.diasuteis = DiasUteis(self)
        self.isbn = ISBN(self)
        self.ibge = IBGE(self)
        self.bancos = Bancos(self)
        self.ncm = NCM(self)
        self.oms = OMS(self)
        self.cambio = Cambio(self)
        self.taxas = Taxas(self)
        self.registrobr = RegistroBR(self)
        self.pix = PIX(self)
        self.dns = DNS(self)
        self.email = Email(self)
        self.ssl = SSL(self)
        self.maps = Maps(self)
        self.trust = Trust(self)

        self.kv = KV(self)
        self.queue = Queue(self)
        self.edgedb = EdgeDB(self)

        self.cron = Cron(self)
        self.uptime = UpTime(self)

        self.qrcode = QRCode(self)
        self.imagem = Imagem(self)
        self.templating = Templating(self)

        self.functions = Functions(self)

        self.auth = Auth(self)
        self.account = Account(self)
