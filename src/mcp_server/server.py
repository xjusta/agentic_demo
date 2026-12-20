"""MCP server: exposes the two tools over streamable HTTP.

MCP (Model Context Protocol) is a standard way for an agent to discover and call tools that
live in another process, possibly on another machine. The agents in src/agent/ know nothing
about the Python functions in src/tools/; they only speak MCP to this server at MCP_SERVER_URL.

Run with `make mcp` (native) or in a container. Config is environment variables only.
Security (auth, per-tool scopes, TLS) is off unless configured; see docs/deep-dives/security.md.
"""

import logging
import os

import httpx2  # the HTTP library fastmcp is built on; comes with fastmcp
from fastmcp import FastMCP
from fastmcp.server.auth import AuthProvider, require_scopes
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from security import tls_verify
from tools import get_pipeline_status, search_runbooks

log = logging.getLogger("mcp_server")

# Every tool here only reads. MCP clients see this hint; tests/test_mcp_server.py fails if a tool
# without it is added, because a tool that changes something must go through the approval gate.
READ_ONLY = {"readOnlyHint": True}


# --- AUTH SEAM ----------------------------------------------------------------------------
def auth_from_env() -> AuthProvider | None:
    """Validate bearer tokens (JWTs) on every MCP request, or return None for no auth.

    MCP_JWKS_URI              the identity provider's key set (OIDC), which handles key
                              rotation. Here: our local Keycloak (compose.secure.yaml). In
                              production: e.g. https://idp.example.com/.well-known/jwks.json
    MCP_JWT_ISSUER / _AUDIENCE  required: a token from another issuer, or meant for another
                              service, is rejected even if its signature is valid.
    """
    jwks_uri = os.environ.get("MCP_JWKS_URI")
    if not jwks_uri:
        log.warning("MCP auth is OFF (no MCP_JWKS_URI). Acceptable only on 127.0.0.1.")
        return None
    from fastmcp.server.auth import JWTVerifier  # lazy: pulls in crypto deps only when used

    # The keys are fetched over https, so this fetch must trust our CA too (TLS_CA_FILE), not
    # only the system's. One client for the server's lifetime; the keys are cached and fetched
    # again when a token names a key ID we have not seen (the IdP rotated its key).
    return JWTVerifier(
        jwks_uri=jwks_uri,
        http_client=httpx2.AsyncClient(verify=tls_verify(), timeout=10),
        issuer=os.environ["MCP_JWT_ISSUER"],      # KeyError on purpose: fail closed, not open
        audience=os.environ["MCP_JWT_AUDIENCE"],
    )
# ------------------------------------------------------------------------------------------


def build_server(auth: AuthProvider | None) -> FastMCP:
    """Create the server. A function (not just a module global) so tests can build one with
    auth on and one with auth off."""
    mcp = FastMCP(
        name="incident-triage-tools",
        instructions="Tools for triaging CI/CD incidents: pipeline status and runbook search.",
        auth=auth,
    )

    # Per-tool authorization: a valid token is not enough, it must also carry the tool's scope.
    # With auth off there is no token to check, so the scope checks are left out as well.
    def scope(name: str):
        return require_scopes(name) if auth else None

    # Registering a plain function as a tool is all it takes. FastMCP builds the tool's JSON
    # schema from the type hints and uses the docstring as the description the model reads to
    # decide when to call it. That is why the docstrings in src/tools/ are written for a model.
    mcp.tool(get_pipeline_status, annotations=READ_ONLY, auth=scope("pipelines:read"))

    @mcp.tool(name="search_runbooks", annotations=READ_ONLY, auth=scope("runbooks:read"))
    def search_runbooks_mcp(query: str, top_k: int = 3) -> list[dict]:
        """Search the team's incident runbooks. Use for questions about errors, causes and fixes.

        It knows nothing about any specific pipeline: for a pipeline's status or failed stage use
        get_pipeline_status instead (or as well, when the question also asks what to do).

        Returns the best matching passages as {title, source, snippet, score}.
        """
        return search_runbooks(query, top_k)  # type: ignore[return-value]

    # Kubernetes and Compose probe this to know the server is ready. It is a plain route, not
    # an MCP endpoint, so it needs no token (and reveals nothing but "ok").
    @mcp.custom_route("/healthz", methods=["GET"])
    async def healthz(_: Request) -> PlainTextResponse:
        return PlainTextResponse("ok")

    return mcp


mcp = build_server(auth_from_env())


def tls_config() -> dict:
    """uvicorn settings for HTTPS when TLS_CERT_FILE and TLS_KEY_FILE are set, else plain HTTP."""
    cert, key = os.environ.get("TLS_CERT_FILE"), os.environ.get("TLS_KEY_FILE")
    if not (cert and key):
        return {}
    return {"ssl_certfile": cert, "ssl_keyfile": key}


if __name__ == "__main__":
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    # 127.0.0.1 by default: nothing listens on all interfaces unless a container sets MCP_HOST.
    mcp.run(
        transport="http",
        host=os.environ.get("MCP_HOST", "127.0.0.1"),
        port=int(os.environ.get("MCP_PORT", "8000")),
        path="/mcp",
        uvicorn_config=tls_config(),
    )
