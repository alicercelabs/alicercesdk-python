"""KV, Queue, Edge DB — the three storage-shaped APIs. Each is scoped to
the calling client automatically (by API key/token), same as every other
resource."""

from __future__ import annotations

from typing import Any


class KV:
    def __init__(self, client) -> None:
        self._client = client

    def list(self, *, cursor: int = 0, count: int = 100) -> dict[str, Any]:
        """Paginated list of the client's key names (not values)."""
        return self._client.request("GET", "/api/v1/kv", params={"cursor": cursor, "count": count})

    def get(self, key: str) -> str:
        """Reads one key's value. Raises ``NotFoundError`` if it doesn't
        exist or expired."""
        return self._client.request("GET", f"/api/v1/kv/{key}")["value"]

    def put(self, key: str, value: str, *, ttl_seconds: int = 0) -> None:
        """Writes a key. ``ttl_seconds=0`` (default) means no expiry."""
        self._client.request(
            "PUT", f"/api/v1/kv/{key}", json={"value": value, "ttl_seconds": ttl_seconds}
        )

    def delete(self, key: str) -> None:
        """Removes a key. Idempotent — deleting a key that doesn't exist
        is not an error."""
        self._client.request("DELETE", f"/api/v1/kv/{key}")


class Queue:
    def __init__(self, client) -> None:
        self._client = client

    def push(self, name: str, message: str) -> None:
        """Appends a message to the end of a FIFO queue (created on first
        use)."""
        self._client.request("POST", f"/api/v1/queue/{name}/push", json={"message": message})

    def pull(self, name: str, *, wait: int = 0) -> str | None:
        """Pulls the oldest message. ``wait`` (0-5 seconds) turns this
        into a short long-poll instead of an immediate empty check.
        Returns ``None`` if the queue is empty."""
        try:
            return self._client.request(
                "POST", f"/api/v1/queue/{name}/pull", params={"wait": wait or None}
            )["message"]
        except Exception as exc:
            from .._exceptions import NotFoundError

            if isinstance(exc, NotFoundError):
                return None
            raise

    def stats(self, name: str) -> dict[str, Any]:
        """Current depth of a queue."""
        return self._client.request("GET", f"/api/v1/queue/{name}/stats")

    def delete(self, name: str) -> None:
        """Removes a queue entirely. Idempotent."""
        self._client.request("DELETE", f"/api/v1/queue/{name}")


class EdgeDB:
    """A SQLite database per client, created on first query — see
    https://alicercelabs.com.br/apis/edgedb."""

    def __init__(self, client) -> None:
        self._client = client

    def list(self) -> list[dict[str, Any]]:
        """Every database this client has."""
        return self._client.request("GET", "/api/v1/edgedb")["databases"]

    def query(self, name: str, sql: str, args: list[Any] | None = None) -> dict[str, Any]:
        """Runs one SQL statement. ``SELECT``/``PRAGMA``/``EXPLAIN``/``WITH``
        return ``{"columns": [...], "rows": [[...]]}``; anything else
        returns ``{"rows_affected": N, "last_insert_id": N}``."""
        return self._client.request(
            "POST", f"/api/v1/edgedb/{name}/query", json={"sql": sql, "args": args or []}
        )

    def delete(self, name: str) -> None:
        """Deletes a database file entirely. Idempotent."""
        self._client.request("DELETE", f"/api/v1/edgedb/{name}")
