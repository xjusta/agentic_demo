"""Keycloak, the default token issuer (docs/deep-dives/security.md, "Keycloak").

Part 1 needs no services: the agent's token handling (cache, refresh before expiry, one retry
on 401) against a fake token endpoint.
Part 2 runs against the live default stack (compose.secure.yaml) and is skipped in plain mode:
real Keycloak tokens, checked by the real MCP server.
"""

import asyncio
import base64
import json
import os
import ssl
from pathlib import Path

import httpx2
import pytest
from fastmcp import Client
from mcp.shared.exceptions import MCPError

from security import ClientCredentialsAuth


# --- Part 1: token handling, no services -----------------------------------------------------
class FakeIssuer(ClientCredentialsAuth):
    """Hands out token-1, token-2, ... instead of calling a real token endpoint."""

    def __init__(self, expires_in: int = 300):
        super().__init__("https://idp.invalid/token", "triage-agent", "secret")
        self.expires_in, self.issued = expires_in, 0

    async def request_token(self) -> dict:
        self.issued += 1
        return {"access_token": f"token-{self.issued}", "expires_in": self.expires_in}


def send(
    auth: ClientCredentialsAuth, n: int, reject: set[str] = frozenset(), pause: float = 0
) -> list[str]:
    """Send n requests through `auth`; the fake server answers 401 to tokens in `reject`.
    Returns the Authorization header of every request the server saw."""
    seen = []

    def server(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.headers["Authorization"])
        return httpx2.Response(401 if request.headers["Authorization"][7:] in reject else 200)

    async def run():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(server), auth=auth) as http:
            for _ in range(n):
                await http.get("https://mcp.invalid/mcp")
                await asyncio.sleep(pause)

    asyncio.run(run())
    return seen


def test_token_is_fetched_once_and_reused():
    auth = FakeIssuer()
    assert send(auth, 3) == ["Bearer token-1"] * 3
    assert auth.issued == 1


def test_token_is_refreshed_before_it_expires():
    auth = FakeIssuer(expires_in=1)  # refreshed after 0.8 s
    seen = send(auth, 3, pause=0.5)
    assert seen == ["Bearer token-1", "Bearer token-1", "Bearer token-2"]


def test_rejected_token_is_replaced_once():
    seen = send(FakeIssuer(), 1, reject={"token-1"})
    assert seen == ["Bearer token-1", "Bearer token-2"]


def test_no_endless_retry_when_the_new_token_is_rejected_too():
    seen = send(FakeIssuer(), 1, reject={"token-1", "token-2"})
    assert len(seen) == 2


# --- Part 2: live stack with Keycloak -------------------------------------------------------
KEYCLOAK = os.environ.get("KEYCLOAK_TEST_URL", "https://127.0.0.1:8443")
REALM = f"{KEYCLOAK}/realms/incident-triage"
TOKEN_URL = f"{REALM}/protocol/openid-connect/token"
MCP_URL = os.environ.get("MCP_TEST_URL", "https://127.0.0.1:8000/mcp")
SECRETS = Path("secrets")
CA = (
    ssl.create_default_context(cafile=str(SECRETS / "ca.crt"))
    if (SECRETS / "ca.crt").exists()
    else None
)


def keycloak_is_up() -> bool:
    if CA is None:
        return False
    try:
        return httpx2.get(REALM, verify=CA, timeout=2).status_code == 200
    except httpx2.HTTPError:
        return False


live = pytest.mark.skipif(
    not keycloak_is_up(),
    reason="Keycloak not running (plain mode, or stack down; docs/deep-dives/security.md)",
)


def secret(name: str) -> str:
    return (SECRETS / name).read_text().strip()


def auth_for(client_id: str, client_secret: str | None = None) -> ClientCredentialsAuth:
    """triage-agent has its own secret; the two test clients share keycloak_test_client_secret."""
    default = (
        "keycloak_client_secret" if client_id == "triage-agent" else "keycloak_test_client_secret"
    )
    return ClientCredentialsAuth(TOKEN_URL, client_id, client_secret or secret(default), verify=CA)


def admin_token() -> str:
    """The bootstrap admin of the master realm (setup and tests only)."""
    r = httpx2.post(
        f"{KEYCLOAK}/realms/master/protocol/openid-connect/token",
        verify=CA,
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": "admin",
            "password": secret("keycloak_admin_password"),
        },
    )
    r.raise_for_status()
    return r.json()["access_token"]


async def visible_tools(auth) -> set[str]:
    async with Client(MCP_URL, auth=auth, verify=CA) as client:
        return {t.name for t in await client.list_tools()}


def claims(token: str) -> dict:
    """Decode a JWT's payload without checking it (only to look; the MCP server checks)."""
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


@live
def test_agent_token_has_the_claims_the_mcp_server_checks():
    token = asyncio.run(auth_for("triage-agent").token())
    c = claims(token)
    assert c["iss"] == "https://keycloak:8443/realms/incident-triage"  # same via 127.0.0.1
    assert c["aud"] == "incident-triage-mcp"
    assert set(c["scope"].split()) == {"pipelines:read", "runbooks:read"}
    assert c["exp"] - c["iat"] == 300  # 5 minutes


@live
def test_agent_with_keycloak_token_sees_both_tools():
    assert asyncio.run(visible_tools(auth_for("triage-agent"))) == {
        "get_pipeline_status",
        "search_runbooks",
    }


@live
def test_client_with_one_scope_sees_one_tool():
    assert asyncio.run(visible_tools(auth_for("test-pipelines-only"))) == {"get_pipeline_status"}


@live
def test_wrong_client_secret_gets_no_token():
    with pytest.raises(httpx2.HTTPStatusError, match="401"):
        asyncio.run(auth_for("triage-agent", "wrong-secret").token())


@live
def test_token_for_another_audience_is_rejected_by_the_mcp_server():
    """Same issuer, valid signature, but no aud=incident-triage-mcp: meant for someone else."""
    with pytest.raises(MCPError):  # the server refused the connection
        asyncio.run(visible_tools(auth_for("test-other-service")))


@live
def test_token_from_another_issuer_is_rejected():
    """A Keycloak token from the master realm: real, signed, but not from our realm."""
    with pytest.raises(MCPError):  # the server refused the connection
        asyncio.run(visible_tools(admin_token()))


@live
def test_disabled_client_gets_no_new_token_but_its_current_token_lives_until_expiry():
    """Revocation with JWTs: disabling the client in Keycloak stops new tokens at once. A token
    already issued stays valid at the MCP server until it expires (at most 5 minutes), because
    the server checks signatures offline and never asks Keycloak. That is why lifetimes are short."""
    admin = httpx2.Client(
        base_url=KEYCLOAK, verify=CA, headers={"Authorization": f"Bearer {admin_token()}"}
    )
    client = admin.get(
        "/admin/realms/incident-triage/clients", params={"clientId": "test-pipelines-only"}
    ).json()[0]
    issued_before = asyncio.run(auth_for("test-pipelines-only").token())
    try:
        admin.put(
            f"/admin/realms/incident-triage/clients/{client['id']}",
            json={**client, "enabled": False},
        ).raise_for_status()
        with pytest.raises(httpx2.HTTPStatusError):
            asyncio.run(auth_for("test-pipelines-only").token())
        assert asyncio.run(visible_tools(issued_before)) == {"get_pipeline_status"}
    finally:
        admin.put(
            f"/admin/realms/incident-triage/clients/{client['id']}",
            json={**client, "enabled": True},
        ).raise_for_status()
