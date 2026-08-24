"""IP, CEP, DNS, Email, SSL, Maps, Trust — the read-only lookup APIs. Every
method here returns the already-unwrapped ``data`` dict from the response
envelope. See https://alicercelabs.com.br/apis/{ip,cep,dns,email,ssl,maps,trust}
for the exact field names each one returns.
"""

from __future__ import annotations

from typing import Any


class IP:
    def __init__(self, client) -> None:
        self._client = client

    def lookup(self, ip: str) -> dict[str, Any]:
        """Geolocates a specific public IPv4/IPv6 address."""
        return self._client.request("GET", f"/api/v1/ip/{ip}")

    def self(self) -> dict[str, Any]:
        """Geolocates the caller — the IP the request itself came from."""
        return self._client.request("GET", "/api/v1/ip/self")


class CEP:
    def __init__(self, client) -> None:
        self._client = client

    def get(self, cep: str, *, ddd: bool = False) -> dict[str, Any]:
        """Looks up an address by CEP (Brazilian postal code). The
        response uses ``municipio``, not ``cidade``, for the city name —
        ``cidade`` is only a query parameter on ``search()``/
        ``neighborhoods()``, never a response field."""
        return self._client.request("GET", f"/api/v1/cep/{cep}", params={"ddd": ddd or None})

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
            "GET", f"/api/v1/cep/distance/{origem}/{destino}", params={"rota": rota or None}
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
        return self._client.request("GET", f"/api/v1/dns/{domain}")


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
        return self._client.request("GET", f"/api/v1/ssl/{domain}")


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
            "GET", f"/api/v1/trust/{domain}", params={"cnpj": cnpj}
        )
