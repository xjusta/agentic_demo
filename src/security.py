"""Client-side security settings, shared by the agents and the RAG code. Environment only.

Everything here is optional. With none of these variables set, the demo runs in plain mode:
plain HTTP, no tokens (fine on 127.0.0.1). The secure mode (the default, compose.secure.yaml,
docs/deep-dives/security.md) sets them:

  TLS_CA_FILE          trust this CA when connecting over https (our local dev CA)
  QDRANT_API_KEY_FILE  API key for Qdrant
  LLM_API_KEY_FILE     API key for the model API (src/llm.py); here the key ollama-proxy requires
  OLLAMA_API_KEY_FILE  the same key, for the Ollama-only jobs (model pin check, make doctor)

and, for the MCP server, a token *request*: the agent asks an authorization server (our local
Keycloak) for a short-lived token (OAuth client-credentials grant):

  MCP_TOKEN_URL           the authorization server's token endpoint
  MCP_CLIENT_ID           this agent's client ID there
  MCP_CLIENT_SECRET_FILE  its client secret

Secrets are read from files, never from the variables themselves (the `*_FILE` convention), so
they do not show up in `docker inspect`, process lists or a copied .env.

Importing this module also turns on log redaction for the whole process (`install_log_redaction`
at the bottom): every component that talks to a service imports it, so none can log a token, a
key or a secret file's contents by accident.
"""

import asyncio
import logging
import os
import re
import ssl
import time
from collections.abc import AsyncGenerator
from pathlib import Path

import httpx2  # the HTTP library fastmcp's client is built on; comes with fastmcp
from fastmcp import Client


def read_secret(var: str) -> str | None:
    """Return the contents of the file named by env var `var`, or None if the var is unset."""
    path = os.environ.get(var)
    return Path(path).read_text().strip() if path else None


def ollama_headers() -> dict[str, str]:
    """Headers for calls to Ollama's own API (the model pin check, make doctor): the proxy's key
    in secure mode, none in plain mode. Ollama has no auth of its own; ollama-proxy
    (src/ollama/Caddyfile.tls) checks this key. The agents and RAG use src/llm.py instead."""
    key = read_secret("OLLAMA_API_KEY_FILE")
    return {"Authorization": f"Bearer {key}"} if key else {}


def tls_verify() -> ssl.SSLContext | bool:
    """What to pass as `verify=` to an HTTP client: our CA if one is configured, else the
    system's default trust store (True). Never False: switching verification off is how
    "temporary" setups get a man in the middle."""
    ca = os.environ.get("TLS_CA_FILE")
    return ssl.create_default_context(cafile=ca) if ca else True


class ClientCredentialsAuth(httpx2.Auth):
    """Get a token from the authorization server, send it, and get a new one before it expires.

    The OAuth 2.0 client-credentials grant: the agent proves who it is with a client ID and
    secret, and gets back a short-lived JWT (5 minutes in our Keycloak realm). The MCP server
    never sees the secret, only the token. httpx calls `async_auth_flow` for every request, so
    expiry is handled here once, for all three agents.

    fastmcp has its own ClientCredentialsOAuthProvider, but it finds the token endpoint through
    the MCP server's discovery metadata, which holds one URL. Our agent reaches Keycloak at a
    different address on the host than in a container, so the endpoint is configured directly.
    """

    def __init__(
        self,
        token_url: str,
        client_id: str,
        client_secret: str,
        verify: ssl.SSLContext | bool = True,
    ) -> None:
        self.token_url, self.client_id, self._secret, self.verify = (
            token_url,
            client_id,
            client_secret,
            verify,
        )
        self._token: str | None = None
        self._refresh_at = 0.0  # time.monotonic() after which we fetch a new token
        self._lock = asyncio.Lock()  # concurrent requests share one fetch, not one each

    async def request_token(self) -> dict:
        """POST to the token endpoint. Returns {access_token, expires_in, ...}."""
        async with httpx2.AsyncClient(verify=self.verify, timeout=10) as http:
            response = await http.post(
                self.token_url,
                data={"grant_type": "client_credentials"},
                auth=(self.client_id, self._secret),
            )
        response.raise_for_status()  # 401 here: wrong client secret, or the client is disabled
        return response.json()

    async def token(self, force: bool = False) -> str:
        async with self._lock:
            if force or self._token is None or time.monotonic() >= self._refresh_at:
                answer = await self.request_token()
                self._token = answer["access_token"]
                # Refresh after 80% of the lifetime, so a request never leaves with a token
                # that runs out on the way.
                self._refresh_at = time.monotonic() + 0.8 * int(answer["expires_in"])
            return self._token

    async def async_auth_flow(
        self, request: httpx2.Request
    ) -> AsyncGenerator[httpx2.Request, httpx2.Response]:
        request.headers["Authorization"] = f"Bearer {await self.token()}"
        response = yield request
        if response.status_code == 401:  # e.g. the server's clock disagrees: one retry, fresh token
            request.headers["Authorization"] = f"Bearer {await self.token(force=True)}"
            yield request

    def sync_auth_flow(self, request):
        raise NotImplementedError("async only")  # fail closed, never send a request without a token


def mcp_auth() -> httpx2.Auth | None:
    """How the agent authenticates to the MCP server: a token from an authorization server
    (MCP_TOKEN_URL), or nothing (plain mode)."""
    if not os.environ.get("MCP_TOKEN_URL"):
        return None
    secret = Path(os.environ["MCP_CLIENT_SECRET_FILE"]).read_text().strip()  # KeyError: fail closed
    return ClientCredentialsAuth(
        os.environ["MCP_TOKEN_URL"], os.environ["MCP_CLIENT_ID"], secret, verify=tls_verify()
    )


def mcp_client() -> Client:
    """The MCP client every agent uses: server URL, credentials and TLS trust from env."""
    return Client(os.environ["MCP_SERVER_URL"], auth=mcp_auth(), verify=tls_verify())


# --- Log redaction --------------------------------------------------------------------------
# Logs end up in places with weaker protection than secrets/ (container logs, a terminal, a log
# collector). Nothing here logs a secret on purpose; this catches the accidents: an exception
# that prints a request, a debug line with a header, a library logging a URL with a key in it.
# Each pattern keeps its `keep` group (the label) and replaces the rest with [REDACTED].
REDACT_PATTERNS = [
    re.compile(r"(?P<keep>)eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}"),  # JWTs
    re.compile(r"(?i)(?P<keep>\b(?:bearer|basic)\s+)[\w.~+/=-]{8,}"),  # Authorization
    re.compile(
        r"(?i)(?P<keep>\b(?:api[-_]?key|client_secret|password|secret|token)"
        r"[\"']?\s*[:=]\s*[\"']?)[^\s\"',&}]{6,}"
    ),  # key=value
    re.compile(
        r"(?P<keep>)-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?"
        r"-----END [A-Z ]*PRIVATE KEY-----"
    ),  # PEM keys
]
_secret_values: set[str] = set()  # contents of the *_FILE secrets this process can read
_installed = False


def redact(text: str) -> str:
    """Replace secret-looking parts of `text` with [REDACTED]."""
    for value in _secret_values:
        text = text.replace(value, "[REDACTED]")
    for pattern in REDACT_PATTERNS:
        text = pattern.sub(r"\g<keep>[REDACTED]", text)
    return text


def install_log_redaction() -> None:
    """Redact every log record this process creates, whichever logger or handler it goes to.

    Also learns the exact values of the secret files named by *_FILE variables (the client
    secret, the Qdrant key), so even a secret that matches no pattern is masked. Certificates
    are public and are skipped. Calling it again re-reads those files.
    """
    global _installed
    _secret_values.clear()
    for var, path in os.environ.items():
        if (
            var.endswith("_FILE")
            and path
            and Path(path).is_file()
            and Path(path).stat().st_size < 8192
        ):
            value = Path(path).read_text(errors="ignore").strip()
            if len(value) >= 12 and not value.startswith("-----BEGIN CERTIFICATE"):
                _secret_values.add(value)
    if _installed:
        return
    make_record = logging.getLogRecordFactory()

    def redacting_factory(*args, **kwargs) -> logging.LogRecord:
        record = make_record(*args, **kwargs)
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - a broken format string: logging reports it, never crash here
            return record
        clean = redact(message)
        if clean != message:
            record.msg, record.args = clean, ()
        return record

    logging.setLogRecordFactory(redacting_factory)
    _installed = True


install_log_redaction()
