"""Account management — registration/login, and the self-service data a
logged-in client can see about their own account: API keys and usage
analytics. ``auth.*`` talks to the product API host; ``account.*`` talks to
the panel backend host (where API keys and usage live) — both are
configured on the client, you never need to think about which is which.
"""

from __future__ import annotations

from typing import Any

from .._client import _seg


class Auth:
    def __init__(self, client) -> None:
        self._client = client

    def register(self, username: str, email: str, password: str) -> dict[str, Any]:
        """Creates an account and returns ``{"user": {...}, "token": "..."}``.
        Also stores the token (a JWT, which expires) on the client, so you
        can start calling other APIs right away. For a credential that
        doesn't expire, follow up with ``client.account.api_keys.create()``."""
        result = self._client.request(
            "POST",
            "/api/v1/user/register",
            json={"username": username, "email": email, "password": password},
        )
        self._client.api_key = result["token"]
        return result

    def login(self, username: str, password: str) -> str:
        """Exchanges username/password for a JWT (HTTP Basic Auth under
        the hood). Stores the token on the client and also returns it.
        The JWT expires; for anything long-running, create an API key with
        ``client.account.api_keys.create()`` and use that instead."""
        result = self._client.request("POST", "/api/v1/user/login", auth=(username, password))
        token = result["token"]
        self._client.api_key = token
        return token

    def me(self) -> dict[str, Any]:
        """The authenticated account's own profile — id, username, email,
        role."""
        return self._client.request("GET", "/api/v1/user/me")

    def delete_account(self) -> None:
        """Deactivates the authenticated account. Irreversible from the
        API's side — think before calling this."""
        self._client.request("DELETE", "/api/v1/user/me")


class APIKeys:
    def __init__(self, client) -> None:
        self._client = client

    def list(self) -> list[dict[str, Any]]:
        return self._client.request("GET", "/api/v1/account/apikeys", base=self._client.account_base)

    def create(self, name: str) -> dict[str, Any]:
        """Creates a new API key. The raw key value (``alk_...``) is only
        ever present in *this* response — save it now, it can't be
        recovered later."""
        return self._client.request(
            "POST", "/api/v1/account/apikeys", base=self._client.account_base, json={"name": name}
        )

    def revoke(self, key_id: int) -> None:
        self._client.request(
            "DELETE", f"/api/v1/account/apikeys/{_seg(key_id)}", base=self._client.account_base
        )


class Account:
    def __init__(self, client) -> None:
        self._client = client
        self.api_keys = APIKeys(client)

    def change_password(self, current_password: str, new_password: str) -> None:
        self._client.request(
            "POST",
            "/api/v1/account/password",
            base=self._client.account_base,
            json={"current_password": current_password, "new_password": new_password},
        )

    def usage(self, *, days: int = 30) -> list[dict[str, Any]]:
        """Your own usage analytics: request counts per API/operation/day
        for the last ``days`` days."""
        return self._client.request(
            "GET", "/api/v1/account/usage", base=self._client.account_base, params={"days": days}
        )
