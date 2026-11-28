"""The read-only lookup APIs (IP, CEP, CNPJ, DNS, Email, SSL, Maps, Trust
and the Brazilian public datasets). Every method here returns the
already-unwrapped ``data`` from the response envelope. See https://alicercelabs.com.br/apis/{ip,cep,dns,email,ssl,maps,trust}
for the exact field names each one returns.
"""

from __future__ import annotations

import builtins
from typing import Any

from .._client import _seg


def _ip_query_params(
    *, fields: list[str] | None, include_source_details: bool, lang: str | None
) -> dict[str, Any]:
    return {
        "fields": ",".join(fields) if fields else None,
        "include": "source_details" if include_source_details else None,
        "lang": lang,
    }


class IP:
    """IP Intelligence — capability-based enrichment: geo, ASN, cloud and
    privacy signals are each resolved from their own best available
    source, independently. A field with no evidence comes back ``None``,
    never a fabricated value."""

    def __init__(self, client) -> None:
        self._client = client

    def lookup(
        self,
        ip: str,
        *,
        fields: list[str] | None = None,
        include_source_details: bool = False,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """Resolves a specific public IPv4/IPv6 address. A private/reserved
        address isn't an error — it comes back as a partial profile
        (``scope``/``routable`` set, the rest ``None``).

        ``fields`` restricts the response to these dot-notation paths (e.g.
        ``["location.country", "network.asn"]``) — ``ip`` is always kept.
        ``include_source_details`` adds ``meta.sources`` (which provider/
        dataset answered each category). ``lang`` (e.g. ``"pt-BR"``) only
        affects geographic names (continent/country/region/city).
        """
        return self._client.request(
            "GET",
            f"/api/v1/ip/{_seg(ip)}",
            params=_ip_query_params(fields=fields, include_source_details=include_source_details, lang=lang),
        )

    def self(
        self,
        *,
        fields: list[str] | None = None,
        include_source_details: bool = False,
        lang: str | None = None,
    ) -> dict[str, Any]:
        """Resolves the caller — the IP the request itself came from. Same
        options as ``lookup()``."""
        return self._client.request(
            "GET",
            "/api/v1/ip/self",
            params=_ip_query_params(fields=fields, include_source_details=include_source_details, lang=lang),
        )

    def self_ip(self) -> str:
        """Only the caller's address, as a plain string (IPv4 or IPv6,
        whichever the connection used). Cheaper to parse than ``self()``
        when the profile isn't needed; same quota as ``self()``."""
        return self._client.request_raw("GET", "/api/v1/ip/self/ip").content.decode().strip()

    def batch(
        self,
        ips: list[str],
        *,
        fields: list[str] | None = None,
        include_source_details: bool = False,
        lang: str | None = None,
    ) -> list[dict[str, Any]]:
        """Resolves up to 100 IPs in one call. Each address is resolved
        independently — one malformed entry never fails the whole batch,
        it just gets ``"success": False`` in its own slot. Returns the
        ``results`` list: ``{"ip": ..., "success": True, "data": {...}}``
        or ``{"ip": ..., "success": False, "error": {"code": ..., "message": ...}}``,
        same order as the input."""
        data = self._client.request(
            "POST",
            "/api/v1/ip/batch",
            json={"ips": ips},
            params=_ip_query_params(fields=fields, include_source_details=include_source_details, lang=lang),
        )
        return data["results"]


class CNPJ:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, cnpj: str) -> dict[str, Any]:
        """Looks up a company by CNPJ, with or without punctuation
        ("33683111000280" or "33.683.111/0002-80"). ``meta.fonte`` in the
        response says which source answered ("local" or "brasilapi").
        Alphanumeric CNPJs (IN RFB 2.229/2024, e.g. "12.ABC.345/01DE-35")
        work the same way, in either case. Punctuation is stripped before
        the call, since the ``/`` in a formatted CNPJ can't travel inside
        a URL path segment; letters are left for the API to validate."""
        digits = "".join(c for c in cnpj if c not in "./- ")
        return self._client.request("GET", f"/api/v1/cnpj/{_seg(digits)}")


class CPF:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, cpf: str) -> dict[str, Any]:
        """Validates a CPF (with or without punctuation) and resolves
        its issuing fiscal region. Pure calculation, no external source."""
        return self._client.request("GET", f"/api/v1/cpf/{_seg(cpf)}")


class Feriados:
    def __init__(self, client) -> None:
        self._client = client

    def list(self, ano: int) -> list[dict[str, Any]]:
        """Brazil's national holidays (fixed and moveable) for a given
        year, 1900 through 2199. Each holiday only shows up from the year
        its law took effect (Consciência Negra from 2024, Nossa Senhora
        Aparecida from 1980). ``categoria`` is "feriado",
        "ponto_facultativo" (Carnaval, Corpus Christi) or
        "data_comemorativa" (Easter)."""
        return self._client.request("GET", f"/api/v1/feriados/{_seg(ano)}")


class DiasUteis:
    def __init__(self, client) -> None:
        self._client = client

    def count(
        self, data_inicial: str, data_final: str, *, feriados: bool = True, facultativos: bool = True
    ) -> dict[str, Any]:
        """Every business day between data_inicial and data_final (both
        YYYY-MM-DD, inclusive), skipping weekends and, unless feriados is
        False, national holidays. facultativos=False counts Carnaval and
        Corpus Christi (federal ponto facultativo, not holidays by law) as
        business days. Range capped at 10 years by the API."""
        params = {"data_inicial": data_inicial, "data_final": data_final}
        if not feriados:
            params["feriados"] = "false"
        if not facultativos:
            params["facultativos"] = "false"
        return self._client.request("GET", "/api/v1/diasuteis", params=params)


class ISBN:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, isbn: str) -> dict[str, Any]:
        """Looks up a book's metadata by ISBN-10 or ISBN-13, with or
        without hyphens. ``meta.fonte`` in the response says which
        source answered ("open-library" or "brasilapi")."""
        return self._client.request("GET", f"/api/v1/isbn/{_seg(isbn)}")


class IBGE:
    def __init__(self, client) -> None:
        self._client = client

    def regioes(self) -> list[dict[str, Any]]:
        """Brazil's 5 macro-regions."""
        return self._client.request("GET", "/api/v1/ibge/regioes")

    def estados(self) -> list[dict[str, Any]]:
        """Every Brazilian state."""
        return self._client.request("GET", "/api/v1/ibge/uf")

    def estado(self, codigo: str) -> dict[str, Any]:
        """Looks up one state by sigla ("SP") or IBGE code ("35")."""
        return self._client.request("GET", f"/api/v1/ibge/uf/{_seg(codigo)}")

    def municipios(self, uf: str) -> list[dict[str, Any]]:
        """Every municipality of a state (sigla, e.g. "SP")."""
        return self._client.request("GET", f"/api/v1/ibge/municipios/{_seg(uf)}")

    def cnae_classes(self) -> list[dict[str, Any]]:
        """Every CNAE (business activity) class."""
        return self._client.request("GET", "/api/v1/ibge/cnae")

    def cnae(self, codigo: str) -> dict[str, Any]:
        """Looks up one CNAE class by code (e.g. "01113")."""
        return self._client.request("GET", f"/api/v1/ibge/cnae/{_seg(codigo)}")


class Bancos:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, codigo: str) -> dict[str, Any]:
        """Looks up a bank by its numeric code (no leading zeros, e.g.
        "1" for Banco do Brasil). No fallback — the source is already
        the Central Bank's own."""
        return self._client.request("GET", f"/api/v1/bancos/{_seg(codigo)}")

    def list(self) -> list[dict[str, Any]]:
        """Every STR participant."""
        return self._client.request("GET", "/api/v1/bancos")


class NCM:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, codigo: str) -> dict[str, Any]:
        """Looks up an NCM code, with or without punctuation. No
        fallback — the source is already Siscomex's own."""
        return self._client.request("GET", f"/api/v1/ncm/{_seg(codigo)}")

    def list(self) -> list[dict[str, Any]]:
        """Every NCM code (around 10 thousand entries, one call). Fetch it
        once and cache it on your side instead of calling per keystroke."""
        return self._client.request("GET", "/api/v1/ncm") or []


class OMS:
    def __init__(self, client) -> None:
        self._client = client

    def cid10(self, codigo: str) -> dict[str, Any]:
        """Looks up an ICD-10 code — a 3-character category ("A00") or
        a subcategory with or without a dot ("A000" or "A00.0"). No
        fallback — the source is already DATASUS's own."""
        return self._client.request("GET", f"/api/v1/oms/cid10/{_seg(codigo)}")

    def list(self) -> list[dict[str, Any]]:
        """Every ICD-10 code with its name (``codigo``, ``nome``), one
        call."""
        return self._client.request("GET", "/api/v1/oms/cid10") or []


class Cambio:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, moeda: str, data: str) -> dict[str, Any]:
        """Looks up a currency's PTAX rate on a date (YYYY-MM-DD).
        ``meta.fonte`` in the response says which source answered
        ("bcb" or "brasilapi")."""
        return self._client.request("GET", f"/api/v1/cambio/{_seg(moeda)}/{_seg(data)}")

    def moedas(self) -> list[dict[str, Any]]:
        """Every currency available for get()."""
        return self._client.request("GET", "/api/v1/cambio/moedas")


class Taxas:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, nome: str) -> dict[str, Any]:
        """An indicator's latest value ("selic", "cdi", "ipca" or "igpm")."""
        return self._client.request("GET", f"/api/v1/taxas/{_seg(nome)}")

    def list(self) -> list[dict[str, Any]]:
        """The latest value of every known indicator."""
        return self._client.request("GET", "/api/v1/taxas")

    def serie(self, nome: str, data_inicial: str, data_final: str) -> builtins.list[dict[str, Any]]:
        """An indicator's historical series between data_inicial and
        data_final (both YYYY-MM-DD, inclusive)."""
        return self._client.request(
            "GET", f"/api/v1/taxas/{_seg(nome)}/serie", params={"inicio": data_inicial, "fim": data_final}
        )


class RegistroBR:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, dominio: str) -> dict[str, Any]:
        """Evaluates whether a .br domain is available or already
        registered. Only .br domains are accepted: anything else is a 400
        (``ValidationError``). ``motivos`` explains why a domain that isn't
        registered still can't be registered. ``meta.fonte`` says which
        source answered ("registro.br" or "brasilapi")."""
        return self._client.request("GET", f"/api/v1/registrobr/{_seg(dominio)}")


class PIX:
    def __init__(self, client) -> None:
        self._client = client

    def participantes(self) -> list[dict[str, Any]]:
        """Every institution participating in PIX. No official
        structured source exists yet (the Central Bank only publishes
        this as a PDF) — this proxies BrasilAPI directly."""
        return self._client.request("GET", "/api/v1/pix/participantes")


class CEP:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, cep: str, *, ddd: bool = False) -> dict[str, Any]:
        """Looks up an address by CEP (Brazilian postal code). The
        response uses ``municipio``, not ``cidade``, for the city name —
        ``cidade`` is only a query parameter on ``search()``/
        ``neighborhoods()``, never a response field."""
        return self._client.request("GET", f"/api/v1/cep/{_seg(cep)}", params={"ddd": ddd or None})

    def search(self, uf: str, cidade: str, logradouro: str) -> list[dict[str, Any]]:
        """Reverse lookup: street name -> CEPs, when you don't have the
        code yet."""
        return self._client.request(
            "GET", "/api/v1/cep/busca", params={"uf": uf, "cidade": cidade, "logradouro": logradouro}
        )

    def cities(self, uf: str) -> list[dict[str, Any]]:
        """Every city AlicerceLabs has CEP data for in a given state."""
        return self._client.request("GET", "/api/v1/cep/cidades", params={"uf": uf})

    def neighborhoods(self, uf: str, cidade: str) -> list[dict[str, Any]]:
        """Every neighborhood in a given city."""
        return self._client.request(
            "GET", "/api/v1/cep/bairros", params={"uf": uf, "cidade": cidade}
        )

    def distance(self, origem: str, destino: str, *, rota: bool = False) -> dict[str, Any]:
        """Straight-line distance between two CEPs — or, with
        ``rota=True``, driving distance/duration too."""
        return self._client.request(
            "GET", f"/api/v1/cep/distance/{_seg(origem)}/{_seg(destino)}", params={"rota": rota or None}
        )

    def bulk(self, ceps: list[str]) -> list[dict[str, Any]]:
        """Looks up several CEPs in one call. Costs one rate-limit unit
        per CEP requested, not one per call — see the CEP docs page.
        Returns a list of ``{"cep": ..., "endereco": {...}}`` (or
        ``{"cep": ..., "erro": "..."}`` for CEPs that failed), one entry
        per CEP requested, same order as the input."""
        return self._client.request("POST", "/api/v1/cep/lote", json={"ceps": ceps})


class DNS:
    def __init__(self, client) -> None:
        self._client = client

    def lookup(self, domain: str) -> dict[str, Any]:
        """A, AAAA, NS, MX, TXT and CNAME records for a domain, plus an
        ads/NSFW blocklist check."""
        return self._client.request("GET", f"/api/v1/dns/{_seg(domain)}")


class Email:
    def __init__(self, client) -> None:
        self._client = client

    def verify(self, email: str) -> dict[str, Any]:
        """Syntax, MX records and (if enabled server-side) an SMTP probe."""
        return self._client.request("GET", "/api/v1/email/verify", params={"email": email})


class SSL:
    def __init__(self, client) -> None:
        self._client = client

    def check(self, domain: str) -> dict[str, Any]:
        """Validity, issuer and SANs for a domain's TLS certificate."""
        return self._client.request("GET", f"/api/v1/ssl/{_seg(domain)}")


class Maps:
    def __init__(self, client) -> None:
        self._client = client

    def geocode(self, address: str) -> dict[str, Any]:
        """Address -> coordinates."""
        return self._client.request("GET", "/api/v1/maps/geocode", params={"address": address})

    def reverse(self, lat: float, lon: float) -> dict[str, Any]:
        """Coordinates -> address."""
        return self._client.request("GET", "/api/v1/maps/reverse", params={"lat": lat, "lon": lon})

    def route(self, from_: str, to: str) -> dict[str, Any]:
        """Driving distance/duration between two ``lat,lon`` points."""
        return self._client.request(
            "GET", "/api/v1/maps/route", params={"from": from_, "to": to}
        )


class Trust:
    def __init__(self, client) -> None:
        self._client = client

    def check(self, domain: str, *, cnpj: str | None = None) -> dict[str, Any]:
        """Composite 0-100 trust score for a domain — SSL, DNS blocklist,
        malware history, domain age, and (for .br domains, or when you
        pass ``cnpj``) business registration status."""
        return self._client.request(
            "GET", f"/api/v1/trust/{_seg(domain)}", params={"cnpj": cnpj}
        )
