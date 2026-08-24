"""Cron and UpTime — the two APIs backed by a long-running daemon the
client can start/stop/check the status of, in addition to the usual
CRUD."""

from __future__ import annotations

from typing import Any


class Cron:
    def __init__(self, client) -> None:
        self._client = client

    def create(self, **job: Any) -> dict[str, Any]:
        """Creates a scheduled job. See the Cron docs page for the full
        field set (``name``, ``schedule``, ``image``, ``command``, ...)."""
        return self._client.request("POST", "/api/v1/cron/jobs", json=job)

    def list(self) -> list[dict[str, Any]]:
        return self._client.request("GET", "/api/v1/cron/jobs")

    def get(self, job_id: str) -> dict[str, Any]:
        return self._client.request("GET", f"/api/v1/cron/jobs/{job_id}")

    def update(self, job_id: str, **fields: Any) -> dict[str, Any]:
        """PUT semantics: this replaces the whole job, not a partial
        patch — pass every field ``create()`` requires, not just the one
        changing."""
        return self._client.request("PUT", f"/api/v1/cron/jobs/{job_id}", json=fields)

    def delete(self, job_id: str) -> None:
        self._client.request("DELETE", f"/api/v1/cron/jobs/{job_id}")

    def trigger(self, job_id: str) -> dict[str, Any]:
        """Runs a job right now, outside its schedule."""
        return self._client.request("POST", f"/api/v1/cron/jobs/{job_id}/trigger")

    def worker_status(self) -> dict[str, Any]:
        return self._client.request("GET", "/api/v1/cron/worker/status")

    def worker_start(self) -> dict[str, Any]:
        return self._client.request("POST", "/api/v1/cron/worker/start")

    def worker_stop(self) -> dict[str, Any]:
        return self._client.request("POST", "/api/v1/cron/worker/stop")


class UpTime:
    def __init__(self, client) -> None:
        self._client = client

    def create(self, url: str, **fields: Any) -> dict[str, Any]:
        """Creates a monitor. ``fields`` can include ``method``,
        ``expected_status``, ``interval_sec``, ``timeout_sec``."""
        return self._client.request("POST", "/api/v1/uptime/monitors", json={"url": url, **fields})

    def list(self) -> list[dict[str, Any]]:
        return self._client.request("GET", "/api/v1/uptime/monitors")

    def get(self, monitor_id: str) -> dict[str, Any]:
        return self._client.request("GET", f"/api/v1/uptime/monitors/{monitor_id}")

    def update(self, monitor_id: str, **fields: Any) -> dict[str, Any]:
        """PUT semantics, same deal as ``Cron.update``: whole-resource
        replace, not a partial patch."""
        return self._client.request("PUT", f"/api/v1/uptime/monitors/{monitor_id}", json=fields)

    def delete(self, monitor_id: str) -> None:
        self._client.request("DELETE", f"/api/v1/uptime/monitors/{monitor_id}")

    def checks(self, monitor_id: str) -> list[dict[str, Any]]:
        """Check history for one monitor."""
        return self._client.request("GET", f"/api/v1/uptime/monitors/{monitor_id}/checks")

    def worker_status(self) -> dict[str, Any]:
        return self._client.request("GET", "/api/v1/uptime/worker/status")

    def worker_start(self) -> dict[str, Any]:
        return self._client.request("POST", "/api/v1/uptime/worker/start")

    def worker_stop(self) -> dict[str, Any]:
        return self._client.request("POST", "/api/v1/uptime/worker/stop")
