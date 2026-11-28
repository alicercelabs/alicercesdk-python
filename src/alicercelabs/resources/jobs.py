"""Cron and UpTime, the two APIs backed by a long-running daemon the
client can check the status of, in addition to the usual CRUD."""

from __future__ import annotations

import builtins
from collections.abc import Iterator
from typing import Any

from .._client import _seg

_MAX_PAGE = 200


def _paginate(fetch, page_size: int) -> Iterator[dict[str, Any]]:
    page_size = max(1, min(page_size, _MAX_PAGE))
    offset = 0
    while True:
        page = fetch(limit=page_size, offset=offset) or []
        yield from page
        if len(page) < page_size:
            return
        offset += len(page)


def _job_body(
    name: str,
    schedule: str,
    image_source: str,
    *,
    image_type: str,
    description: str | None,
    command: str | None,
    env_vars: dict[str, str] | None,
    memory_limit: str | None,
    timeout_sec: int | None,
    missed_runs: str | None,
    allow_concurrent: bool | None,
    extra: dict[str, Any],
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": name,
        "schedule": schedule,
        "image_type": image_type,
        "image_source": image_source,
        "description": description,
        "command": command,
        "env_vars": env_vars,
        "memory_limit": memory_limit,
        "timeout_sec": timeout_sec,
        "missed_runs": missed_runs,
        "allow_concurrent": allow_concurrent,
        **extra,
    }
    return {k: v for k, v in body.items() if v is not None}


class Cron:
    """Scheduled jobs. Each job runs a WASM function the same account
    already published with ``client.functions.deploy()``: no Docker, no
    filesystem, outbound HTTP(S) only through the ``alicerce.http_request``
    host function. See https://alicercelabs.com.br/apis/cron for the ABI.

    Limits enforced by the API: ``memory_limit`` up to ``"256m"`` (default
    ``"64m"``), ``timeout_sec`` up to 900 (default 60), at most 20 active
    jobs per account. ``image_type`` other than ``"function"`` (the old
    ``"image"``/``"git"`` Docker jobs) is rejected with ``ValidationError``.
    """

    def __init__(self, client) -> None:
        self._client = client

    def create(
        self,
        name: str,
        schedule: str,
        image_source: str,
        *,
        image_type: str = "function",
        description: str | None = None,
        command: str | None = None,
        env_vars: dict[str, str] | None = None,
        memory_limit: str | None = None,
        timeout_sec: int | None = None,
        missed_runs: str | None = None,
        allow_concurrent: bool | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        """Creates a scheduled job that runs the function named
        ``image_source`` (published by this same account) on ``schedule``
        (5-field cron expression or ``@daily``-style descriptor).

        ``command`` becomes the function's arguments (``os.Args[1:]``),
        split on spaces; ``env_vars`` become its WASI environment.
        ``missed_runs`` is ``"skip"`` (default) or ``"run_once"``.
        ``allow_concurrent=False`` (default) skips a run while the previous
        one is still going. ``cpu_limit`` is still accepted by the API for
        compatibility, but ignored; pass it through ``extra`` if you must.

        Raises ``ValidationError`` if the function isn't published, the
        schedule is invalid, a limit is exceeded or the account already has
        20 active jobs."""
        body = _job_body(
            name,
            schedule,
            image_source,
            image_type=image_type,
            description=description,
            command=command,
            env_vars=env_vars,
            memory_limit=memory_limit,
            timeout_sec=timeout_sec,
            missed_runs=missed_runs,
            allow_concurrent=allow_concurrent,
            extra=extra,
        )
        return self._client.request("POST", "/api/v1/cron/jobs", json=body)

    def list(self, *, limit: int | None = None, offset: int | None = None) -> list[dict[str, Any]]:
        """One page of the account's active jobs, newest first. The API
        returns 50 per page by default (``limit`` up to 200); use
        ``iter_all()`` to walk every job."""
        return self._client.request("GET", "/api/v1/cron/jobs", params={"limit": limit, "offset": offset})

    def iter_all(self, *, page_size: int = _MAX_PAGE) -> Iterator[dict[str, Any]]:
        """Every active job, fetching ``page_size`` at a time."""
        return _paginate(self.list, page_size)

    def get(self, job_id: str) -> dict[str, Any]:
        return self._client.request("GET", f"/api/v1/cron/jobs/{_seg(job_id)}")

    def update(
        self,
        job_id: str,
        name: str,
        schedule: str,
        image_source: str,
        *,
        image_type: str = "function",
        description: str | None = None,
        command: str | None = None,
        env_vars: dict[str, str] | None = None,
        memory_limit: str | None = None,
        timeout_sec: int | None = None,
        missed_runs: str | None = None,
        allow_concurrent: bool | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        """PUT semantics: this replaces the whole job, not a partial
        patch. Omitted optional fields go back to their defaults. Same
        arguments and validation as ``create()``."""
        body = _job_body(
            name,
            schedule,
            image_source,
            image_type=image_type,
            description=description,
            command=command,
            env_vars=env_vars,
            memory_limit=memory_limit,
            timeout_sec=timeout_sec,
            missed_runs=missed_runs,
            allow_concurrent=allow_concurrent,
            extra=extra,
        )
        return self._client.request("PUT", f"/api/v1/cron/jobs/{_seg(job_id)}", json=body)

    def delete(self, job_id: str) -> None:
        """Deactivates a job. Doesn't touch the function it runs."""
        self._client.request("DELETE", f"/api/v1/cron/jobs/{_seg(job_id)}")

    def trigger(self, job_id: str) -> dict[str, Any]:
        """Asks the worker to run a job right now, outside its schedule.
        Returns as soon as the request is queued, not when the run ends."""
        return self._client.request("POST", f"/api/v1/cron/jobs/{_seg(job_id)}/trigger")

    def worker_status(self) -> dict[str, Any]:
        """``{"status": "running"}`` or ``{"status": "stopped"}``."""
        return self._client.request("GET", "/api/v1/cron/worker/status")

    def worker_start(self) -> dict[str, Any]:
        """Admin only (``ForbiddenError`` for any other account). Starts
        the daemon shared by every account on the instance."""
        return self._client.request("POST", "/api/v1/cron/worker/start")

    def worker_stop(self) -> dict[str, Any]:
        """Admin only (``ForbiddenError`` for any other account). Stops
        the daemon shared by every account on the instance."""
        return self._client.request("POST", "/api/v1/cron/worker/stop")


class UpTime:
    def __init__(self, client) -> None:
        self._client = client

    def create(self, url: str, **fields: Any) -> dict[str, Any]:
        """Creates a monitor. ``fields`` can include ``name``, ``method``,
        ``expected_status``, ``interval_sec``, ``timeout_sec``."""
        return self._client.request("POST", "/api/v1/uptime/monitors", json={"url": url, **fields})

    def list(self, *, limit: int | None = None, offset: int | None = None) -> list[dict[str, Any]]:
        """One page of the account's monitors. 50 per page by default
        (``limit`` up to 200); use ``iter_all()`` to walk every monitor."""
        return self._client.request("GET", "/api/v1/uptime/monitors", params={"limit": limit, "offset": offset})

    def iter_all(self, *, page_size: int = _MAX_PAGE) -> Iterator[dict[str, Any]]:
        """Every monitor, fetching ``page_size`` at a time."""
        return _paginate(self.list, page_size)

    def get(self, monitor_id: str) -> dict[str, Any]:
        return self._client.request("GET", f"/api/v1/uptime/monitors/{_seg(monitor_id)}")

    def update(self, monitor_id: str, **fields: Any) -> dict[str, Any]:
        """PUT semantics, same deal as ``Cron.update``: whole-resource
        replace, not a partial patch."""
        return self._client.request("PUT", f"/api/v1/uptime/monitors/{_seg(monitor_id)}", json=fields)

    def delete(self, monitor_id: str) -> None:
        self._client.request("DELETE", f"/api/v1/uptime/monitors/{_seg(monitor_id)}")

    def checks(self, monitor_id: str, *, limit: int | None = None) -> builtins.list[dict[str, Any]]:
        """Most recent checks for one monitor. 50 by default, ``limit``
        up to 200. The API has no offset here, so older checks past 200
        aren't reachable."""
        return self._client.request(
            "GET", f"/api/v1/uptime/monitors/{_seg(monitor_id)}/checks", params={"limit": limit}
        )

    def worker_status(self) -> dict[str, Any]:
        return self._client.request("GET", "/api/v1/uptime/worker/status")

    def worker_start(self) -> dict[str, Any]:
        """Admin only (``ForbiddenError`` for any other account)."""
        return self._client.request("POST", "/api/v1/uptime/worker/start")

    def worker_stop(self) -> dict[str, Any]:
        """Admin only (``ForbiddenError`` for any other account)."""
        return self._client.request("POST", "/api/v1/uptime/worker/stop")
