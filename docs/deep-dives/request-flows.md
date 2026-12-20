# Current flow: information and authorization

> **Deep dive**, optional. Best read after [Part 9](../course/09-secure-mode.md). [Back to the course](../course/README.md)

**Status: describes what is built now.** This page is the single picture of how data and
credentials move. **Update it in the same change as any change to services, ports, credentials
or checks**. Section 2 has one full sequence
diagram per mode; the other sections describe the default (secure with Keycloak).
When to use which mode: [security.md](security.md), "Which mode when".

## 1. Setup: who creates which secret (by `make up`; renewed and rotated later)

```
 make up / make secrets
          │
          ▼
 scripts/dev_secrets.py ──writes──► secrets/   (host folder, gitignored)
   │
   ├─ CA key + ca.crt ──signs──► mcp-server.crt/.key
   │                             vector-db.crt/.key
   │                             ollama-proxy.crt/.key
   │                             keycloak.crt/.key
   │
   ├─ qdrant_api_key                            random string
   ├─ ollama_api_key                            random; ollama-proxy requires it
   ├─ keycloak_client_secret                    random; the agent's client secret
   ├─ keycloak_test_client_secret               random; the two test clients
   └─ keycloak_admin_password                   random; Keycloak's bootstrap admin
```

The script also renews certificates that expire within 30 days and can rotate everything
(`make secrets-status`, `make secrets-rotate`; [security.md](security.md), section 4).

Keycloak makes its own token-signing key when it starts; it never leaves Keycloak (the MCP
server fetches only the public half: arrows 6 and 7 in section 2.1).

Compose mounts these files read-only at `/run/secrets/` (files, not environment variables):

| File | Goes to | Used for |
|---|---|---|
| `ca.crt` | mcp-server, agent (container) | trust: verify the other services' certificates |
| `mcp-server.crt/.key` | mcp-server | serve https |
| `vector-db.crt/.key` | vector-db (Qdrant) | serve https |
| `ollama-proxy.crt/.key` | ollama-proxy (Caddy) | serve https |
| `keycloak.crt/.key` | keycloak | serve https |
| `keycloak_client_secret` | keycloak, agent (container) | Keycloak fills it into the realm at import; the agent proves its identity with it |
| `keycloak_test_client_secret`, `keycloak_admin_password` | keycloak | test clients; admin for setup and tests |
| `qdrant_api_key` | vector-db, mcp-server | Qdrant requires it; mcp-server sends it |
| `ollama_api_key` | ollama-proxy, mcp-server, agent (container) | Caddy requires it (Ollama has no auth of its own); the others send it |
| `ca.key` | **nobody** (host only) | signs the certificates; never mounted into a container |

Agents started natively (`make run`, `make eval`) read the same files from `secrets/` through the
paths in `.env` (`TLS_CA_FILE`, `MCP_CLIENT_SECRET_FILE`, `OLLAMA_API_KEY_FILE`).

## 2. Who talks to whom, in order: one diagram per mode

Read each diagram top to bottom: time moves down, and every arrow is one message. Mermaid
numbers the arrows itself (1, 2, 3, ... in order), and the table under each diagram has one row
per number. Each diagram is numbered on its own, so number 5 means different things in
different modes. Solid arrow = a request, dashed arrow = its answer.
(Mermaid: GitHub renders it; in VS Code use a Mermaid preview extension. Diagram source is plain text.)

Both show one tool call for a question about runbooks (`search_runbooks`). For
`get_pipeline_status`, the MCP server reads mocked data itself, so the arrows to Ollama and
Qdrant inside the tool call do not happen. After the tool result, the agent sends it back to
the model, and the loop repeats until the model answers without asking for a tool.

### 2.1 Secure with Keycloak (default, `.env.example`)

```mermaid
sequenceDiagram
    autonumber
    participant A as Agent
    participant K as Keycloak
    participant M as MCP server
    participant O as Ollama<br/>(via Caddy)
    participant Q as Qdrant

    A->>O: question + tool list + api key (https)
    O-->>A: "call search_runbooks with ..."
    A->>K: token request: client ID + secret (https)
    K-->>A: access token (JWT, 5 min)
    A->>M: tool call + Bearer token (https)
    M->>K: get Keycloak's public keys (https, first call only)
    K-->>M: public keys (JWKS)
    Note over M: check the token with the keys, then scope and arguments
    M->>O: text to embed + api key (https)
    O-->>M: vector
    M->>Q: vector search + api-key (https)
    Q-->>M: matching runbook chunks
    M-->>A: tool result
    A->>O: tool result back to the model + api key (https)
    O-->>A: final answer
```

| # | From → to | What and why | Credential sent | Checked by |
|---|---|---|---|---|
| 1 | agent → Ollama (via Caddy) | the question and the list of tools the model may ask for (`POST /v1/chat/completions`) | `Authorization: Bearer <ollama_api_key>` | Caddy checks the key and allows only the endpoints the repo uses (no model management); agent checks Caddy's certificate against `ca.crt`. Ollama itself checks nothing |
| 2 | Ollama → agent | the model asks for a tool call | | |
| 3 | agent → Keycloak | the agent needs a token for the MCP server, so it asks Keycloak (client-credentials grant) | client ID + secret | Keycloak: right secret, client enabled. Agent checks Keycloak's certificate |
| 4 | Keycloak → agent | access token: `iss=https://keycloak:8443/realms/incident-triage`, `aud=incident-triage-mcp`, `scope="pipelines:read runbooks:read"`, valid 300 s | | |
| 5 | agent → MCP server | the tool call | `Authorization: Bearer <token>` | MCP server, section 3 |
| 6 | MCP server → Keycloak | to check a token's signature the server needs Keycloak's public key. It asks only on the first call (and if Keycloak's key changes); afterwards it uses its copy | none (public keys) | MCP server checks Keycloak's certificate |
| 7 | Keycloak → MCP server | the public keys (JWKS) | | |
| 8 | MCP server → Ollama (via Caddy) | the search text, to turn it into a vector (`POST /v1/embeddings`) | `Authorization: Bearer <ollama_api_key>` | as 1 |
| 9 | Ollama → MCP server | the vector | | |
| 10 | MCP server → Qdrant | vector search | `api-key: <qdrant_api_key>` | Qdrant checks the key; MCP server checks Qdrant's certificate |
| 11 | Qdrant → MCP server | the best matching runbook chunks | | |
| 12 | MCP server → agent | the tool result | | |
| 13 | agent → Ollama | the tool result, back to the model | `Authorization: Bearer <ollama_api_key>` | as 1 |
| 14 | Ollama → agent | the answer (or another tool call: then from 2 again) | | |

On the next tool call the agent reuses its token, so 3 and 4 are skipped, and the MCP server
reuses its copy of the keys, so 6 and 7 are skipped too. After 4 of the token's 5 minutes, the
agent does 3 and 4 again before its next call.

Two consequences. The issuer is pinned (`KC_HOSTNAME`), so a token the agent fetched through
`127.0.0.1:8443` on the host still matches what the MCP server expects. And disabling the agent's
client in Keycloak stops 3, but a token already issued works until it expires: in 5 the server
checks the token with its copy of the keys and does not ask Keycloak ([security.md](security.md)).

### 2.2 Plain (`.env.plain.example`)

No TLS, no tokens, no API key, no issuer: nobody checks who is calling. Acceptable only because
every port binds to `127.0.0.1`.

```mermaid
sequenceDiagram
    autonumber
    participant A as Agent
    participant M as MCP server
    participant O as Ollama<br/>(via Caddy)
    participant Q as Qdrant

    A->>O: question + tool list (http)
    O-->>A: "call search_runbooks with ..."
    A->>M: tool call (http, no token)
    Note over M: check the arguments only
    M->>O: text to embed (http)
    O-->>M: vector
    M->>Q: vector search (http, no api-key)
    Q-->>M: matching runbook chunks
    M-->>A: tool result
    A->>O: tool result back to the model (http)
    O-->>A: final answer
```

| # | From → to | What and why | Credential sent | Checked by |
|---|---|---|---|---|
| 1 | agent → Ollama (via Caddy, plain http) | the question and the tool list | none | Caddy allows only the endpoints the repo uses (no model management); no key |
| 2 | Ollama → agent | the model asks for a tool call | | |
| 3 | agent → MCP server | the tool call | none | MCP server checks the arguments only; every caller sees both tools |
| 4 | MCP server → Ollama (via Caddy) | the search text, to turn it into a vector | none | as 1 |
| 5 | Ollama → MCP server | the vector | | |
| 6 | MCP server → Qdrant | vector search | none | nobody |
| 7 | Qdrant → MCP server | the best matching runbook chunks | | |
| 8 | MCP server → agent | the tool result | | |
| 9 | agent → Ollama | the tool result, back to the model | none | as 1 |
| 10 | Ollama → agent | the answer (or another tool call: then from 2 again) | | |

## 3. What the MCP server checks on a tool call (secure mode)

```
 request ──► valid JWT? ──► tool allowed by scope? ──► arguments valid? ──► run the tool
             signature (Keycloak's JWKS)  get_pipeline_status → pipelines:read    pipeline name pattern,
                                          search_runbooks     → runbooks:read     query cut at 500 chars
             issuer, audience, expiry
             │ no: 401                    │ no: tool is hidden ("Unknown tool")
```

`/healthz` is the only route without a token. Both tools are marked read-only (a test enforces it).
In plain mode only the argument checks run.

## 4. Loading the runbooks (`make ingest`, runs on the host)

```
 data/corpus/*.md ─► chunk ─► injection check ─► embed ─────────────────► upsert
                              (quarantine and     POST /v1/embeddings      into Qdrant
                              log bad chunks)     via ollama-proxy,        https + api-key
                                                  https + api key
```
Ingest talks to the model API (through ollama-proxy) and to Qdrant directly. It does not go through the MCP server, so no MCP
token is involved.

## 5. Ports on the host (all `127.0.0.1`)

| Port | Service | Notes |
|---|---|---|
| 11435 | ollama-proxy (Caddy) → Ollama | https and an API key (plain http, no key in plain mode); only the OpenAI-compatible chat, embeddings and models calls (`/v1/...`), plus Ollama's tags and version, pass; anything else is a 403. Ollama's own port 11434 is **not** published in either mode |
| 6333 | Qdrant | https, needs the API key |
| 8000 | MCP server | https, needs the token (except `/healthz`) |
| 8443 | Keycloak | https; token endpoint for agents on the host, and the admin console. Not present in plain mode |

Inside the Compose network the same services are reached by name (`ollama-proxy:8443`, or `ollama-proxy:8080` in plain mode,
`vector-db:6333`, `mcp-server:8000`, `keycloak:8443`). Keycloak's management port 9000
(health) listens on 127.0.0.1 inside its container only.

## 5a. Network: no internet at run time

All services share one Compose network with outbound NAT switched off: they reach each other by
name and the host reaches the published ports above, but no container reaches the internet.
Model downloads (`make pull-models`) run in `ollama-pull`, a one-off container on a second
network that has internet, sharing the model volume; it exits when the pull is done, and the
digests are then checked against `models.lock`.
Ollama itself is not on the shared network: it sits on a third, `internal` network that only
ollama-proxy joins, so no other container can reach its plain port `ollama:11434` and skip the
proxy's checks. Its model volume is mounted read-only; only `ollama-pull` writes to it.

```
 internet ◄── ollama-pull (one-off, `downloads` network) ──writes──► ollama-models volume
                                                                            │ reads (read-only)
 host 127.0.0.1 ───┬──► ollama-proxy ══► ollama ◄───────────────────────────┘
 mcp-server, agent ┘
   ── `default` network: no outbound NAT, no internet
   ══ `ollama` network: internal, only ollama-proxy and ollama
```

## 6. Where the flow is still weak
- **Ollama's auth is one shared key at the proxy.** Every client sends the same key, so the
  proxy cannot tell the agent from the MCP server, and the key does not expire (rotate it with
  `make secrets-rotate`). Ollama itself still has none; it relies on being reachable only through
  the proxy. Plain mode has no key, only the endpoint allowlist.
- **Revocation is not instant.** A token stays valid at the MCP server until it expires (5
  minutes).
- **Keycloak keeps nothing**: embedded database on a tmpfs, realm re-imported on every start. A
  client disabled in the admin console is enabled again after a restart.
- **No mutual TLS:** servers prove themselves to clients, but clients don't present certificates.
- **No audit log** of which token called which tool.
