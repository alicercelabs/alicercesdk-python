"""Account management — registration/login, and the self-service data a
logged-in client can see about their own account: API keys and usage
analytics. ``auth.*`` talks to the product API host; ``account.*`` talks to
the panel backend host (where API keys and usage live) — both are
configured on the client, you never need to think about which is which.
"""

from __future__ import annotations

from typing import Any


class Auth:
    def __init__(self, client) -> None:
        self._client = client

    def register(self, username: str, email: str, password: str) -> dict[str, Any]:
        """Creates an account and returns ``{"user": {...}, "token": "..."}``.
        Also stores the token on the client, so you can start calling
        other APIs right away without a separate ``login()``."""
        result = self._client.request(
            "POST",
            "/api/v1/user/register",
            json={"username": username, "email": email, "password": password},
        )
        self._client.api_key = result["token"]
        return result

    def login(self, username: str, password: str) -> str:
        """Exchanges username/password for a token (HTTP Basic Auth under
        the hood). Stores the token on the client and also returns it, in
        case you want to persist it yourself for next time."""
        import requests

        resp = requests.request(
            "POST",
            self._client.api_base + "/api/v1/user/login",
            auth=(username, password),
            timeout=self._client.timeout,
        )
        self._client._raise_for_error(resp)
        token = resp.json()["data"]["token"]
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
            "DELETE", f"/api/v1/account/apikeys/{key_id}", base=self._client.account_base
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
