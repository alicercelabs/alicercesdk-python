"""QRCode, Imagem, Templating: the APIs whose successful response is a
raw file (a PNG, a transformed image, a PDF), not the usual JSON envelope.
Every method here returns a ``BinaryResponse``: call ``.save(path)`` on it,
or use ``.content``/``.content_type`` directly.
"""

from __future__ import annotations

from typing import Any

from .._client import BinaryResponse


class QRCode:
    def __init__(self, client) -> None:
        self._client = client

    def generate(self, data: str, *, size: int = 256) -> BinaryResponse:
        """Generates a QR code PNG for arbitrary text or a URL."""
        return self._client.request_raw(
            "GET", "/api/v1/qrcode", params={"data": data, "size": size}
        )

    def pix(
        self,
        *,
        chave: str,
        nome: str,
        cidade: str,
        valor: float | None = None,
        txid: str | None = None,
        descricao: str | None = None,
        size: int = 256,
    ) -> BinaryResponse:
        """Generates a static Pix QR code: builds the EMV/BR Code payload
        from the recipient's key/name/city (plus optional amount/txid/
        description) and renders it, same encoder and cache as
        ``generate()``. Doesn't validate that ``chave`` actually exists,
        that needs the Central Bank's DICT, out of scope here, only its
        format and length.

        The response's ``.headers["X-Pix-Copia-Cola"]`` carries the same
        payload as plain text (the "copia e cola" code), for when you want
        to show both."""
        return self._client.request_raw(
            "GET",
            "/api/v1/qrcode/pix",
            params={
                "chave": chave,
                "nome": nome,
                "cidade": cidade,
                "valor": valor,
                "txid": txid,
                "descricao": descricao,
                "size": size,
            },
        )


class Imagem:
    """Image transforms, see https://alicercelabs.com.br/apis/imagem for
    the full list of query parameters (``resize``, ``crop``, ``rotate``,
    ``format``, ``quality``, ``watermark_text``, ``grayscale``, ``blur``,
    ``round``, and many more, added over several phases of the API).
    Passed through as-is via ``**params`` so this SDK doesn't go stale as
    new ones ship server-side.

    Images above 40 megapixels (width x height, checked before decoding)
    are rejected with ``ValidationError``.
    """

    def __init__(self, client) -> None:
        self._client = client

    def transform(
        self,
        image: bytes | None = None,
        *,
        url: str | None = None,
        **params: Any,
    ) -> BinaryResponse:
        """Transforms an image, either uploaded directly (``image=``) or
        fetched server-side (``url=``). Exactly one of the two is
        required. ``params`` are the transform's query string, e.g.
        ``resize="200x200"``, ``format="jpeg"``, ``grayscale=True``."""
        if (image is None) == (url is None):
            raise ValueError("pass exactly one of image= or url=")
        query = dict(params)
        if url is not None:
            query["url"] = url
        return self._client.request_raw(
            "POST", "/api/v1/imagem/transform", params=query, data=image
        )

    def analyze(self, image: bytes | None = None, *, url: str | None = None) -> dict[str, Any]:
        """Returns metadata about an image (dimensions, dominant color,
        palette, BlurHash) without transforming it, in the normal JSON
        envelope, not raw bytes."""
        if (image is None) == (url is None):
            raise ValueError("pass exactly one of image= or url=")
        params = {"url": url} if url is not None else None
        return self._client.request("POST", "/api/v1/imagem/analyze", params=params, data=image)


class Templating:
    def __init__(self, client) -> None:
        self._client = client

    def invoice(
        self,
        *,
        issuer: dict[str, Any],
        recipient: dict[str, Any],
        items: list[dict[str, Any]],
        invoice_number: str | None = None,
        currency: str | None = None,
        notes: str | None = None,
    ) -> BinaryResponse:
        """Generates an invoice PDF. Totals are always computed
        server-side from ``quantity``/``unit_price`` in each item."""
        body = {
            "issuer": issuer,
            "recipient": recipient,
            "items": items,
            "invoice_number": invoice_number,
            "currency": currency,
            "notes": notes,
        }
        body = {k: v for k, v in body.items() if v is not None}
        return self._client.request_raw("POST", "/api/v1/templating/invoice", json=body)
