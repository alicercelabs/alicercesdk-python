"""KV, Queue, Edge DB: the three storage-shaped APIs. Each is scoped to
the calling client automatically (by API key/token), same as every other
resource."""

from __future__ import annotations

import builtins
from typing import Any

from .._client import _seg
from .._exceptions import NotFoundError


class KV:
    """Key-value storage. Per-account limits (defaults, tunable by the
    instance admin): 1000 keys, 64 KB per value, 32 MB total counting
    every key and value. Passing the total raises ``QuotaExceededError``
    (413); passing the key count or value size raises ``ValidationError``
    (400). The key ``__keys__`` is reserved and also gets 400."""

    def __init__(self, client) -> None:
        self._client = client

    def list(self, *, cursor: int = 0, count: int = 100) -> dict[str, Any]:
        """One page of the client's key names (not values):
        ``{"keys": [...], "next_cursor": N, "total": N}``. Pass
        ``next_cursor`` back as ``cursor``; ``0`` means the listing ended."""
        return self._client.request("GET", "/api/v1/kv", params={"cursor": cursor, "count": count})

    def get(self, key: str) -> str:
        """Reads one key's value. Raises ``NotFoundError`` if it doesn't
        exist or expired."""
        return self._client.request("GET", f"/api/v1/kv/{_seg(key)}")["value"]

    def put(self, key: str, value: str, *, ttl_seconds: int = 0) -> None:
        """Writes a key. ``ttl_seconds=0`` (default) means no expiry.
        Raises ``QuotaExceededError`` when the account's storage quota is
        used up; updating an existing key with a smaller value still
        works."""
        self._client.request(
            "PUT", f"/api/v1/kv/{_seg(key)}", json={"value": value, "ttl_seconds": ttl_seconds}
        )

    def delete(self, key: str) -> None:
        """Removes a key. Idempotent: deleting a key that doesn't exist
        is not an error."""
        self._client.request("DELETE", f"/api/v1/kv/{_seg(key)}")


class Queue:
    """FIFO queues. Per-account limits (defaults): 100 non-empty queues,
    64 MB total across every queue, 10,000 messages per queue, 256 KB per
    message. The first two raise ``QuotaExceededError`` (413) on push, the
    last two ``ValidationError`` (400)."""

    def __init__(self, client) -> None:
        self._client = client

    def push(self, name: str, message: str) -> None:
        """Appends a message to the end of a FIFO queue (created on first
        use)."""
        self._client.request("POST", f"/api/v1/queue/{_seg(name)}/push", json={"message": message})

    def pull(self, name: str, *, wait: int = 0) -> str | None:
        """Pulls the oldest message. ``wait`` (0-5 seconds) turns this
        into a short long-poll instead of an immediate empty check.
        Returns ``None`` if the queue is empty."""
        try:
            return self._client.request(
                "POST", f"/api/v1/queue/{_seg(name)}/pull", params={"wait": wait or None}
            )["message"]
        except NotFoundError:
            return None

    def stats(self, name: str) -> dict[str, Any]:
        """Current depth of a queue."""
        return self._client.request("GET", f"/api/v1/queue/{_seg(name)}/stats")

    def delete(self, name: str) -> None:
        """Removes a queue entirely. Idempotent."""
        self._client.request("DELETE", f"/api/v1/queue/{_seg(name)}")


class EdgeDB:
    """A SQLite database per client, created on first query, see
    https://alicercelabs.com.br/apis/edgedb.

    The API runs every statement through SQLite's authorizer: ``ATTACH``,
    ``DETACH``, ``VACUUM``, ``load_extension``, anything in the ``temp``
    schema and most PRAGMAs are rejected with ``ValidationError``. The
    PRAGMAs that pass are the schema introspection ones (``table_info``,
    ``table_xinfo``, ``table_list``, ``index_list``, ``index_info``,
    ``index_xinfo``, ``foreign_key_list``)."""

    def __init__(self, client) -> None:
        self._client = client

    def list(self) -> list[dict[str, Any]]:
        """Every database this client has."""
        return self._client.request("GET", "/api/v1/edgedb")["databases"] or []

    def query(self, name: str, sql: str, args: builtins.list[Any] | None = None) -> dict[str, Any]:
        """Runs one SQL statement.

        ``SELECT``/``PRAGMA``/``EXPLAIN``/``WITH``/``VALUES`` return
        ``{"columns": [...], "rows": [[...]], "truncated": bool}``. The API
        keeps at most 1000 rows and 4 MB of cell data per result; past
        that it returns the rows that fit and ``truncated`` is ``True``, so
        check it (or paginate with ``LIMIT``/``OFFSET``) before assuming
        you got everything.

        Anything else returns ``{"rows_affected": N, "last_insert_id": N}``.

        The API omits empty fields; this method fills them back in
        (``rows=[]``, ``truncated=False``, zeros for a write) so the shape
        is always the same."""
        result = self._client.request(
            "POST", f"/api/v1/edgedb/{_seg(name)}/query", json={"sql": sql, "args": args or []}
        )
        result = dict(result or {})
        if "columns" in result:
            result["rows"] = result.get("rows") or []
            result["truncated"] = bool(result.get("truncated", False))
        else:
            result.setdefault("rows_affected", 0)
            result.setdefault("last_insert_id", 0)
        return result

    def delete(self, name: str) -> None:
        """Deletes a database file entirely. Idempotent."""
        self._client.request("DELETE", f"/api/v1/edgedb/{_seg(name)}")
