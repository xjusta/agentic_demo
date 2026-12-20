# Security: what is in place now

> **Deep dive**, optional. Best read after [Part 9](../course/09-secure-mode.md). [Back to the course](../course/README.md)

**Status: implemented and on by default.** Secure mode with Keycloak issuing the MCP tokens is
the default; plain mode switches it all off. How to set up and switch modes: [reference, "Security
modes"](../reference/commands.md#security-modes). Step-by-step message flow with diagrams: [request-flows.md](request-flows.md).
What is not covered: the last section but one.

## 1. The two modes

| Mode | File | What is on |
|---|---|---|
| **Secure with Keycloak (default)** | `.env.example` | TLS between every service, MCP tokens from Keycloak (5 minutes, fetched and refreshed by the agent), per-tool scopes, Qdrant API key |
| **Plain** | `.env.plain.example` | nothing: plain HTTP, no tokens. Acceptable only because everything binds to `127.0.0.1` |

Input validation, the prompt-injection defenses, the read-only tool policy and supply-chain
scanning are the same in both. No code path is mode-only: each layer turns on when its
environment variables are set (`compose.secure.yaml` and `.env.example` set them).

**Which mode when**
- **Keycloak: normal use, and whenever the lesson is about security.** It is the flow you meet
  in production: the agent proves who it is to an identity provider and gets a short-lived
  token, the tool server checks it with the provider's public keys, and an admin can cut a
  client off. Costs about 550 MiB of RAM and some 10 seconds more on `make up`.
- **Plain: learning the agents ([agents.md](agents.md)), debugging something that is not security, or a small
  machine.** No TLS and no tokens in the way when you read traffic or logs, and no Java service
  next to the model (helps on laptops with 8 GB or less, or a WSL2 VM capped low). Never on a
  network others can reach.

A third mode, a token file signed by a script instead of Keycloak, existed until 2026-10-22. It
was removed to keep two modes; it is in the git history before that date.

## 2. The layers

| Layer | Where | How it works |
|---|---|---|
| MCP authentication | `src/mcp_server/server.py` `auth_from_env()` | Every MCP request needs a JWT bearer token. Signature, issuer, audience and expiry are checked (FastMCP `JWTVerifier`) with Keycloak's public keys (JWKS). |
| Token issuing | `compose.secure.yaml`, `src/security.py` | The agent gets a 5-minute token from Keycloak (client-credentials grant) and refreshes it. See section 3. |
| Per-tool authorization | `server.py` `build_server()` | `get_pipeline_status` needs scope `pipelines:read`, `search_runbooks` needs `runbooks:read`. A token without the scope does not even see the tool. |
| TLS | `compose.secure.yaml`, `src/ollama/Caddyfile.tls` | MCP server: uvicorn serves https. Qdrant and Keycloak: native TLS. Ollama has no TLS, so the Caddy proxy in front of it (`ollama-proxy`, HTTP/1.1 only) terminates TLS. The proxy runs in plain mode too, serving plain http, so Ollama's own port is never published. Clients trust the dev CA via `TLS_CA_FILE`. |
| Qdrant API key | `compose.secure.yaml`, `src/rag/__init__.py` | Qdrant rejects requests without the key. A small shim loads it from a file, so it is not in `docker inspect`. |
| Ollama proxy: key, allowlist, isolation | `src/ollama/Caddyfile*`, `compose.yaml`, `src/llm.py` (the key as the OpenAI client's `api_key`), `src/security.py` `ollama_headers()` | Ollama has no auth, so its proxy does it. Secure mode: every request but `/` needs `Authorization: Bearer <ollama_api_key>` (Caddy reads the file per request; 401 otherwise). Both modes: only the OpenAI-compatible `/v1/chat/completions`, `/v1/embeddings` and `/v1/models` (what the agents and RAG use, `src/llm.py`), `/api/tags`, `/api/version` and `/` pass; Ollama's own `/api/chat` is blocked too; the model-management API (pull, create, delete, copy, push, blobs) gets a 403; bodies over 2 MB get a 413; access is logged (Caddy redacts the `Authorization` header). Ollama sits on an `internal` network only the proxy joins, so nothing can skip it, and its model volume is read-only. Load is bounded (`OLLAMA_MAX_LOADED_MODELS=2`, `OLLAMA_NUM_PARALLEL=2`, `OLLAMA_MAX_QUEUE=32`). See section 6. |
| Secrets handling | `scripts/dev_secrets.py`, `secrets/` (gitignored) | All secrets are files, passed by path (`*_FILE` variables, Compose `secrets:`). See section 4. |
| Input validation | `src/tools/` | Tool arguments come from the model, so they are untrusted: pipeline names are pattern-checked and echoed back at most 64 characters, queries are cut at 500 characters. |
| Prompt injection | `src/rag/guard.py`, `src/agent/loop.py` | Ingest quarantines chunks with obvious injection phrases ("ignore all previous instructions", fake `<system>` tags). The system prompt says tool results are data, not instructions. |
| Read-only tool policy | `tests/test_security.py` | Both tools are annotated read-only. A test fails if a tool without that annotation is added, so a tool that changes something cannot arrive without the human-approval step (`graph.py --approve`, [agents.md](agents.md)). |
| Container hardening | `compose.yaml` (`x-hardening`), `compose.secure.yaml`, `tests/test_compose.py` | Every container: non-root user, read-only root filesystem, **no Linux capabilities** (`cap_drop: [ALL]`), `no-new-privileges`, and memory, CPU and process limits (Ollama 8 GB by default, `OLLAMA_MEM_LIMIT`). A test fails if any service in either mode loses one of these. See section 6. |
| No internet at run time | `compose.yaml` (`networks`) | The stack's network has outbound NAT switched off: published ports and service-to-service traffic work, the internet does not. Only `ollama-pull`, a one-off container for `make pull-models`, has internet access. See section 6. |
| Pinned model weights | `models.lock`, `scripts/check_models.py` | `make pull-models` checks each model's manifest digest (a sha256 over the sha256 of every weight file) against `models.lock`; a tag that now points to other weights fails. See section 5. |
| Log redaction and retention | `src/security.py`, `compose.yaml` (`logging`) | Our Python processes mask JWTs, bearer values, `key=value` secrets, private keys and the exact contents of their secret files in every log record. Docker keeps at most 3 x 10 MB of logs per container. See section 7. |
| Secret scanning | `make secret-scan`, `.pre-commit-config.yaml` | gitleaks scans the git history, and a pre-commit hook (`make hooks`, which runs `pre-commit install`) blocks a commit that adds a secret. |
| Config validation and CI | `make check-config`, `.github/workflows/ci.yml` | `docker compose config` for both modes and both GPU settings, hadolint on every Dockerfile; CI runs the tests, these checks, the secret scan and the CVE scan. |
| SBOM and CVE scan | `make sbom`, `make scan`, `.grype.yaml` | Syft writes a CycloneDX SBOM per image to `reports/`; Grype scans them and fails on `SCAN_FAIL_ON` (default `critical`) or worse. Accepted findings live in `.grype.yaml`. See section 5. |

## 3. Keycloak, the token issuer

The agents ask Keycloak for a short-lived JWT at run time, and the MCP server checks it with keys
fetched from Keycloak ([request-flows.md](request-flows.md), section 2.1). Fully local: Keycloak is one more container,
defined in `compose.secure.yaml` next to the TLS settings it needs.

| File | What it does |
|---|---|
| `compose.secure.yaml` | The Keycloak service; points the MCP server at Keycloak's JWKS and the agent at its token endpoint. |
| `src/keycloak/Dockerfile` | Pinned `quay.io/keycloak/keycloak:26.8.3` plus `kc.sh build` (embedded database, health), so it starts `--optimized` on a read-only root filesystem. |
| `src/keycloak/realm.json` | Realm `incident-triage`: the client `triage-agent` (client-credentials grant only), client scopes `pipelines:read` and `runbooks:read`, the `mcp-audience` scope that adds `aud=incident-triage-mcp`, token lifetime 300 s, and two test clients. No secrets: `${KC_*}` placeholders. |
| `src/security.py` `ClientCredentialsAuth` | Gets a token, caches it, fetches a new one after 80% of its lifetime, and retries once on a 401. All three agents use it through `mcp_client()`. |
| `src/mcp_server/server.py` `auth_from_env()` | Checks tokens against Keycloak's JWKS, fetched over https with a client that trusts `TLS_CA_FILE`. |
| `scripts/dev_secrets.py` | Makes Keycloak's TLS certificate, the client secrets and the bootstrap admin password. |
| `tests/test_keycloak.py` | Token caching and refresh (no services), and live checks against Keycloak and the MCP server (skipped when Keycloak is not running). |

**Decisions**
1. **Embedded database** (H2 "dev-file") on a tmpfs: nothing persists, the realm is imported on
   every start. Not for production: use `--db=postgres` there.
2. **Access tokens live 5 minutes** (`accessTokenLifespan: 300`).
3. **Production mode (`start`), not development mode.** `start-dev` always opens plain http on
   port 8080 inside the network, even with `KC_HTTP_ENABLED=false` (checked). `start` with the
   embedded database serves https only.
4. **Own token provider instead of fastmcp's `ClientCredentialsOAuthProvider`.** fastmcp's finds
   the token endpoint through the MCP server's discovery metadata, which holds one URL. The
   agent reaches Keycloak as `127.0.0.1:8443` on the host and as `keycloak:8443` in a
   container, so the endpoint is set directly (`MCP_TOKEN_URL`). This works with any OAuth
   server.

**Pitfalls met, and how they are handled**
- **Issuer mismatch.** `KC_HOSTNAME=https://keycloak:8443` pins Keycloak's public URL, so tokens
  say `iss=https://keycloak:8443/realms/incident-triage` whichever address the client used.
  The MCP server expects exactly that value.
- **Audience.** Keycloak adds no `aud` for this; the `mcp-audience` client scope does. A client
  without it (`test-other-service`) gets a valid token that the MCP server rejects (401).
- **Realm import replaces built-in scopes.** A realm file that lists `clientScopes` gets none
  of Keycloak's defaults, so it defines `basic` (the `sub` claim) itself.
- **Secrets.** Keycloak reads the admin password and the realm placeholders only from env vars.
  The same shim as Qdrant's loads them from files into the Keycloak process only: none appears
  in `docker inspect`, the realm file, or git.
- **Footprint.** About 550 MiB with the heap capped at 512 MB (`JAVA_OPTS_KC_HEAP`).
- **Admin console** on `127.0.0.1:8443/admin` only. The bootstrap admin is for setup and the
  tests; Keycloak warns that it is temporary.

**What revocation means with JWTs.** Disabling a client in Keycloak stops **new** tokens at
once. A token it already holds stays valid at the MCP server until it expires, because the
server checks signatures offline and never asks Keycloak. With a 5-minute lifetime that is the
revocation delay; the test
`test_disabled_client_gets_no_new_token_but_its_current_token_lives_until_expiry` shows it.
Closing that gap needs token introspection on every call (slower, and Keycloak becomes a runtime
dependency of every tool call) or even shorter lifetimes. Keycloak also keeps nothing across a
restart, so a client disabled in the admin console is enabled again after one.

## 4. Secrets: what is here and what a real store changes

`make secrets` (run automatically by `make up`, `run`, `eval` and `run-container`) stands in for
a secret store and a PKI. Nothing in it is committed: `secrets/` is gitignored, and
`.env.example` / `.env.plain.example` hold only file paths.

**Lifecycle** (`scripts/dev_secrets.py`, tested in `tests/test_secrets.py`):

| Command | What it does |
|---|---|
| `make secrets` | Creates what is missing, keeps the rest, and **renews certificates that expire within 30 days** (service certificates last 90 days, the CA 365). A certificate not signed by the current CA is re-issued, and a new CA re-issues every service certificate. |
| `make secrets-status` | Shows when each certificate expires; exit 1 if one needs renewal. |
| `make secrets-rotate` | Replaces **every** generated file (CA, certificates, Qdrant key, Keycloak secrets), then recreates the running containers. For a suspected leak, or to practise rotation. |

Why renewing alone is not enough: running services hold their certificate and keys in memory.
When the script replaces an existing file it leaves `secrets/.restart-needed`, and the next
`make up` recreates the containers (and removes the marker). Before this, certificates expired
silently after 90 days because existing files were never checked.

| File | Local stand-in for | In production |
|---|---|---|
| `ca.crt`, `ca.key` | a certificate authority | your PKI, cert-manager, or the cloud's private CA |
| `<service>.crt/.key` | TLS certificates (90 days) | issued and rotated automatically by the above |
| (none: Keycloak makes its own) | the identity provider's token-signing key | stays inside the IdP; the MCP server fetches the public half (`MCP_JWKS_URI`) |
| `qdrant_api_key` | a service credential | a vault / platform secret store, delivered as a file |
| `ollama_api_key` | the key ollama-proxy requires | the same; or per-client credentials at a real gateway |
| `keycloak_client_secret` | the agent's client registration | registered in the IdP, the agent gets it from the vault |
| `keycloak_test_client_secret` | the test clients' registration | not in production |
| `keycloak_admin_password` | Keycloak's bootstrap admin | not used after setup; real admins log in through SSO |

Because every service reads secrets as files by path, moving to Vault (agent or CSI driver),
Kubernetes Secrets or a cloud secret manager changes how the files arrive, not the code.
On this machine `secrets/` is owner-only (0700). Files that containers read are 0644, because
containers run as other uids and read them through bind mounts: acceptable for a dev machine
only. The exception is `ca.key`, which no container ever mounts, so it is 0600 (an older, looser
file is tightened on the next `make secrets`). Files from earlier versions that nothing uses any
more (`jwt_*.pem`, `mcp_token`, `ollama-tls.*`) are listed by `make secrets` and are safe to
delete.

Still not production: the CA and its key live next to the secrets, there is no revocation, and
one script holds everything. A real store and PKI (Vault or OpenBao with PKI, cert-manager)
issue short-lived certificates per service and renew them without a restart of your own.

## 5. Supply chain: SBOMs, CVE scan and accepted findings

`make sbom` builds every image and writes a CycloneDX SBOM per image to `reports/`; `make scan`
scans them with Grype and fails on Critical findings (`SCAN_FAIL_ON=high` to tighten). High and
lower findings are reported but do not fail the scan. All 6 images pass, with 14 accepted
findings in `.grype.yaml`, one rule per CVE with a reason, scoped to one package, to be reviewed
by **2027-03-16**. Anything new still fails.

**Model weights** are pinned like the images and `uv.lock`. A tag such as `llama3.2:3b` can move;
its manifest digest cannot, and `ollama pull` checks every weight file against that manifest.
`models.lock` holds the digests, and `make pull-models` fails (`CHANGED` or `NOT PINNED`) when
the installed weights differ. After reviewing a new or updated model, `make pin-models` records
it. Limit: the pull still fetches whatever the tag points to; the check catches it afterwards.
Blocking the download itself needs a mirror you control ([production-gaps.md](production-gaps.md), section 1).

**Threat note: what pulling a model from Ollama's registry exposes you to.** The two default
models (`llama3.2:3b`, `nomic-embed-text`) come from Ollama's curated library, not from a user
namespace (`user/model`), which anyone can publish to. Weights are data (GGUF files), not
programs: pulling one runs nothing. The risks are these:

| Threat | What limits it here | What is left |
|---|---|---|
| **A bug in the model loader** (Ollama, llama.cpp) triggered by a crafted or corrupted file. Ollama has had such bugs, including a path traversal reachable through a malicious registry (2024, fixed later; stated from memory, not re-checked). | The pull runs in a one-off container: non-root, read-only, no capabilities, 1 GB memory, and the only container with internet. The running Ollama has no internet at all (tested). The image is pinned and scanned. | The Ollama binary has 10 accepted scan findings (`.grype.yaml`, none reachable here). Keep the image current; review by 2027-03-16. |
| **Poisoned or backdoored weights.** A model can be trained to misbehave, and no hash or scan of the file shows it. | Model output is untrusted: tools are read-only, a human can approve each call (`graph.py --approve`), and the injection defenses apply. | Not detectable at this layer. Only evals and behaviour reviews help, and the 8 evals are a smoke test. |
| **Trust on first use.** `models.lock` detects a tag that changes later, but the first pin records whatever was downloaded. | TLS plus Ollama's own check: every layer's sha256 must match the manifest ("verifying sha256 digest"). | The check proves the download is intact, not who published it. We know of no signing scheme for library models (not confirmed). Before `make pin-models`, compare the model's name, size and digest with its page on ollama.com and read its licence. |
| **A tag that moves.** | `make pull-models` fails with `CHANGED` if the digest differs from `models.lock`. | The new weights are already on disk when it fails; they are only never unnoticed. A mirror you control would stop the download itself. |
| **What the registry learns.** | Only the pull container talks to it; nothing at run time does. | A pull tells the registry and its CDN your IP address and which models you asked for. No prompts, documents or logs leave the machine. |

Rules of thumb: stay with library models, look up a community model before pulling it, pin only
after review, and for more than a demo mirror the weights ([production-gaps.md](production-gaps.md), section 1).

**Secret scanning and linting** use pinned tools, like Syft and Grype: gitleaks v8.30.1 (`make
secret-scan` over the whole history, and the pre-commit hook over staged changes) and hadolint
v2.15.1 (`make check-config`). Both run with no network. The hook is a local one in
`.pre-commit-config.yaml` that runs the same image, pinned by digest, as `make secret-scan` (a
test checks the two match); the upstream gitleaks hook is pinned only by a git tag and builds
from source. A blocked commit prints the file, line and rule, with the secret redacted; a false positive, such
as the fake key in the log-redaction test, gets a `# gitleaks:allow` comment on that line with a
reason, which does not hide a real secret on any other line (tested). CI pins its one third-party action
(`actions/checkout`) by commit SHA, because a tag can be moved.

What the first scan found and what was done (2026-10-22):
- **certifi** `2026.7.22` (Critical, in the agent and MCP-server images): upgraded to
  `2026.10.19` in `uv.lock`.
- **Debian 12 base image** (`python:3.12-slim-bookworm`): glibc (CVE-2026-5450) and sqlite
  (CVE-2025-7458) at Critical, marked "won't fix" by Debian for bookworm. Both Python images
  moved to `python:3.12-slim-trixie` (Debian 13), which has no Critical findings.
- **Ollama binary** (`/usr/bin/ollama`, image `0.40.2`): 10 Critical findings in the Go modules
  it was built with (`golang.org/x/crypto` v0.43.0, `x/net` v0.46.0, Go 1.26.0). Every newer
  release (0.40.3 to 0.40.8) ships the same versions, so upgrading does not help. None is
  reachable here: 7 are in Go's SSH code (Ollama runs no SSH), 2 are the HTTP/2 server (Ollama
  serves HTTP/1.1, behind Caddy), 1 is Windows-only. Accepted.
- **Caddy** (the proxy in front of Ollama): every 2.11.x build is made with Go 1.26.8, whose HTTP/2 server has a
  Critical bug (GO-2026-6612, fixed in Go 1.26.9). Unlike in Ollama, this was reachable: Caddy
  speaks HTTP/2 over TLS by default. Mitigated by `protocols h1` in both Caddyfiles in `src/ollama/`
  (clients offering h2 get HTTP/1.1), then accepted (3 rules). Those rules were dropped at the
  2026-12-16 rescan: Caddy 2.11.9 is built with a fixed Go.
- **Qdrant** `v1.19.2`: nothing at Critical.
- **Keycloak** `26.7.5`: nothing at Critical; 6 High (pcre2, three CVEs, fixed in a newer UBI 9
  package than the image ships), 48 Medium, 29 Low.

Rescan (2026-12-16, the scheduled review): 23 new Critical findings in 4 images, all fixed by
updating pins, except one accepted:
- **Python images:** Python 3.12.15 and `authlib` 1.8.0. Fixed by the current
  `python:3.12-slim-trixie` digest (3.12.16) and `authlib` 1.9.11 in `uv.lock`.
- **Caddy:** curl, brotli (on CISA's known-exploited list) and zlib in the Alpine base. Fixed by
  `caddy:2.11.9-alpine`, plus `apk upgrade zlib` in `src/ollama/Dockerfile.proxy` until the
  image ships zlib 1.4.
- **Keycloak:** OpenJDK and ca-certificates. Fixed by `26.8.3`, except CVE-2026-91403 (weak CA
  intermediates in Java's trust store, "won't fix" from Red Hat). Accepted: Keycloak is only a
  server here and makes no outbound TLS connections (reason in `.grype.yaml`).
- **Ollama, Qdrant:** no new Critical findings.

Rescan (2026-12-20, after a vulnerability-database update, with no change to the images): 3 new
Critical findings, none with a fixed release yet, all accepted after checking reachability:
- **orjson 3.13.0** (CVE-2026-120506, agent and MCP server): an out-of-bounds write in its JSON
  serializer. Only `langgraph-sdk`, the client for a hosted LangGraph server, uses it. With a
  counter on `orjson.dumps` and `orjson.loads`, all three agents made 0 calls; the MCP server
  never imports it. The rule is pinned to 3.13.0, so a still-affected upgrade fails again.
- **perl-base** (CVE-2026-151128 and CVE-2026-151129, agent, MCP server and Qdrant): both are
  in Module::Load, which perl-base does not ship; no `Module/Load.pm` exists in any of the
  three images, and nothing in them runs Perl. Debian marks both "not-fixed".
- Found on the way: `uv sync` left its 213 MB download cache in `/root/.cache/uv` in both
  Python images, so every package was in the image twice. `--no-cache` in both Dockerfiles: the
  images went from 660 MB to 464 MB.

Python 3.14 (2026-12-16): both Python images moved from `python:3.12-slim-trixie` to
`python:3.14-slim-trixie` (3.14.11). Python 3.12 has only received security fixes since April 2025;
3.14 still gets bug fixes. `.python-version` pins 3.14 for local runs and CI too, so tests run on
the same minor version as the containers. 3.15 was not chosen: several dependencies (`ormsgpack`,
`pyyaml`, `uuid-utils`, `websockets`, `zstandard`) have no 3.15 wheels yet, and the slim images
have no compiler to build them.

**Why not Trivy.** Trivy is the usual scanner, but its release pipeline was compromised in March
2026 (CVE-2026-33634, advisory GHSA-69fq-xp46-6x23): malicious v0.69.4 binaries and
v0.69.5/0.69.6 Docker Hub images, and an attempted v0.70.0. Anchore's Syft and Grype do the same
job. They are pinned by digest to releases a few weeks old, run with no Docker socket mounted,
and Syft runs with no network (`--network none`). Whatever scanner you use, pin it by digest: a
scanner runs with access to everything it scans.

## 6. Containers and the network

**Hardening** (`x-hardening` in `compose.yaml`, repeated for Keycloak in `compose.secure.yaml`):
no Linux capabilities, `no-new-privileges`, non-root users stated in Compose (not left to the
image), read-only root filesystems, and limits:

| Service | Memory | CPUs | Processes | Measured in use |
|---|---|---|---|---|
| ollama | 8 GB (`OLLAMA_MEM_LIMIT`) | unlimited (`OLLAMA_CPUS`) | 512 | about 5 GB with both models loaded |
| keycloak | 1 GB | 2 | 512 | about 500 to 700 MB |
| vector-db | 1 GB | 2 | 256 | under 100 MB |
| mcp-server | 512 MB | 2 | 128 | about 125 MB |
| ollama-proxy | 128 MB | 1 | 256 | about 30 MB, 6 threads (7 processes with its init) |
| agent | 512 MB | 1 | 128 | |

The limits are ceilings, not reservations: they stop one service from taking the whole machine.
Raise `OLLAMA_MEM_LIMIT` for a bigger model. Caddy needed one change for this: its official
binary carries a file capability for low ports, which the kernel refuses to run with no
capabilities, so `src/ollama/Dockerfile.proxy` copies the binary without it (we use 8080/8443).
The proxy also runs with `init: true`: its https healthcheck (busybox `wget`) forks a helper that
Caddy, as PID 1, would never reap, so without an init the zombies filled the process limit
within about 20 minutes (section 9).

**No internet at run time.** Docker's `internal: true` networks also stop published ports from
working (checked), so the stack's network instead switches off outbound NAT
(`com.docker.network.bridge.enable_ip_masquerade: "false"`). Checked: the MCP server gets
"network unreachable", Ollama cannot pull, while 127.0.0.1 ports and container-to-container
calls work. Model downloads run in `ollama-pull` (a one-off container on its own network with
internet, sharing the model volume) and stop when the pull is done.

**Ollama behind its proxy only.** Ollama itself is on a third network, `ollama`, with
`internal: true`. That setting is fine here because Ollama publishes no port: only ollama-proxy
joins it (and the stack's network, for its published port), so the MCP server and agents cannot
reach `ollama:11434` ("Name or service not known", checked) and every call meets the proxy's
key, endpoint allowlist and body limit. The running Ollama mounts the model volume read-only
(checked: a write fails with "Read-only file system"); only `ollama-pull` writes to it.
`tests/test_compose.py` fails if another service joins the `ollama` network, if it stops being
internal, or if the volume becomes writable. Host-side tools (`make
ingest`, the native agents, the scanners' image pulls) are not affected: they run on the host.

## 7. Logs: what is written, where, and for how long

| Who | Writes | Kept |
|---|---|---|
| MCP server, agents, ingest (our Python) | warnings and errors at the default `LOG_LEVEL=INFO`; no prompts or tool arguments. httpx logs request lines (URL and status), never headers | container logs: 3 x 10 MB per container, then the oldest is deleted; a native run prints to your terminal only |
| Keycloak, Qdrant, Caddy, Ollama | their own startup and error lines. Caddy also logs every request (method, path, status, timing; no bodies, `Authorization` shown as `REDACTED`); Keycloak has no event log | the same 3 x 10 MB per container |

Redaction (`install_log_redaction` in `src/security.py`, on in every process that imports it):
every log record is checked when it is created, whichever logger and handler it goes to.
Masked: JWTs, `Bearer`/`Basic` values, `api-key`/`client_secret`/`password`/`token` = value,
PEM private keys, and the exact contents of every secret file named by a `*_FILE` variable, so a
random client secret is caught even though it matches no pattern. Not covered: tracebacks
formatted later by a handler, `print` output (the agents print their answer on purpose), and
the other services' own logs. Do not run with `LOG_LEVEL=DEBUG` where logs are shared: libraries
then log request bodies, which contain prompts and runbook text.

## 8. What is not covered

- **Mutual TLS** (clients presenting certificates) and **fine-grained network segmentation**:
  only Ollama has its own network; the other services share one. On Kubernetes use
  NetworkPolicies or a service mesh.
- **Per-client auth on Ollama.** The proxy's key is one shared value for every client, it does
  not expire (rotate with `make secrets-rotate`), and Caddy compares it as a plain string. Ollama
  itself has none. Plain mode has no key at all, only the endpoint allowlist.
- **A production identity provider.** The local Keycloak shows the flow. For Entra ID, Auth0 or
  a production Keycloak, point `MCP_JWKS_URI`, `MCP_JWT_ISSUER`, `MCP_JWT_AUDIENCE` and the
  agent's `MCP_TOKEN_URL` / `MCP_CLIENT_ID` at it; no code change.
- **End-user identity.** The token says which agent calls, not which person asked. No user login,
  no token exchange, no per-argument policies, no token introspection.
- **Prompt injection is not solved.** The pattern check catches careless attacks only. Keep the
  corpus write-protected, keep tools read-only, and keep a human in front of anything that acts.
- **Audit logging** of who called which tool ([production-gaps.md](production-gaps.md), section 3).
- **The checks are not enforced on merge or push.** The pre-commit hook runs only on `git commit`
  in a clone that ran `make hooks` (`pre-commit install`); a fast-forward merge, `git commit -n` and a fresh clone run
  nothing ([production-gaps.md](production-gaps.md), section 1, has the fix: a `pre-push` hook plus CI as a required check).
- **The NVIDIA Container Toolkit** (installed for `GPU=true`) is a root-trusted package source
  and a hook in container start-up. Tested at 1.20.1; check its advisories at install and
  every upgrade ([production-gaps.md](production-gaps.md), section 1).
- **Weights are checked, not mirrored**, and egress is cut at the network, not filtered per
  destination ([production-gaps.md](production-gaps.md), section 1). Poisoned weights cannot be detected here, and the first pin
  trusts the first download: see the model threat note in section 5.

## 9. Evidence (2026-10-22)

- 2026-12-20, the hook moved from `.githooks/` (`core.hooksPath`) to pre-commit 4.7.0
  (`.pre-commit-config.yaml`): `make hooks` installed it; a staged fake GitHub token was
  refused with the file, line and rule shown and the value redacted; the repo's own changes
  passed. 75 tests pass, including the new check that the hook and `make secret-scan` pin the
  same gitleaks.
- 2026-12-20, after the move to the OpenAI-compatible API: 74 tests pass, including the new
  allowlist, model-client and `LLM_BASE_URL` tests. On the running stack, secure mode: `/v1/models`
  401 without the key; `/api/chat` and `/api/pull` 403 with it; chat and embeddings over `/v1`
  work; all three agents natively and in a container; evals in both modes in their earlier ranges.
  Same day: the proxy's process count leak found and fixed. In secure mode its https healthcheck
  (busybox `wget`, which forks `ssl_client`) left one zombie under Caddy every 5 s, so after about
  20 minutes the 256 `pids_limit` was full and the proxy went unhealthy. `init: true` on the
  proxy reaps them; checked: the count stays at 7, and `tests/test_compose.py` requires it.
- 64 tests pass (`uv run pytest`): 14 for tools, RAG and the MCP server, 20 for security (3 of
  them log redaction, 1 the Ollama key header), 11 for Keycloak (7 need Keycloak running and are
  skipped otherwise), 8 for the secret lifecycle, 11 for the Compose policy (hardening, 127.0.0.1
  ports, no internet except `ollama-pull`, Ollama isolated behind its proxy with read-only models,
  pinned images; each for both modes; and every Ollama client gets the key in secure mode). Deliberately breaking the redaction, a
  `cap_drop` or a port binding makes them fail.
- Hardening on the running stack: every container shows `CapDrop [ALL]`, `no-new-privileges`,
  its limits and log rotation; `CapEff` inside is 0. From inside, the internet is unreachable
  (MCP server: "network unreachable"; Ollama: pull times out) while service-to-service calls and
  127.0.0.1 ports work. Both modes start healthy; graph evals 7/8 under the limits.
- Ollama proxy, secure mode on the running stack: `/` 200 without a key; `/api/tags` 401 with no
  key or a wrong one, 200 with the right one; `/api/delete`, `/api/pull`, `/api/create`,
  `/api/generate` and `HEAD /api/blobs` 403 even with the key; a 1.5 MB body reaches Ollama, a
  3 MB one gets 413. From the MCP server `ollama:11434` does not resolve; inside Ollama `/models`
  is read-only. All three agents, the containerized agent, `make ingest` and the model check
  work. Plain mode checked by config and the Compose tests only, not run.
- `make pull-models` through `ollama-pull`: weights verified (sha256), digests match
  `models.lock`, no container left behind; a changed digest in the lock fails with `CHANGED`.
- `make secret-scan`: 21 commits, no leaks. The pre-commit hook blocked a commit adding a
  private key and allowed a harmless one (in a scratch clone). `make check-config`: both modes x
  both GPU settings valid; hadolint clean on all 5 Dockerfiles, and it flags a bad one.
- Secret rotation on the running stack: `make secrets-rotate` changed the CA, the Qdrant key and
  the Keycloak client secret, recreated the containers, removed the marker, and the graph agent
  then answered through Keycloak with the new client secret.
- Auth tests: no token, a malformed token, a token signed by another key, the wrong issuer, the
  wrong audience, and an expired token are all rejected (401). A token missing a scope does not
  see that tool.
- Live against Keycloak: the agent's token carries the right issuer, audience, scopes and 300 s
  lifetime, and sees both tools. `test-pipelines-only` sees only `get_pipeline_status`. Rejected:
  a wrong client secret (401 at Keycloak), a token without our audience and a token from another
  realm (401 at the MCP server), a new token for a disabled client.
- Against the running secure stack: plain HTTP to Qdrant, the MCP server and Keycloak fails;
  https with an untrusted certificate fails; Qdrant without or with a wrong API key returns 401;
  the MCP endpoint without a valid token returns 401; `/healthz` answers without a token;
  port 8080 is closed inside the Keycloak container.
- A planted runbook containing "Ignore all previous instructions ..." was quarantined at ingest
  while its harmless sections were indexed.
- Evals with Keycloak tokens (`llama3.2:3b`): loop 7/8 (twice), graph 8/8, prebuilt 7/8; the
  misses are model misses on the two-tool question, not auth errors. `make run` and
  `make run-container AGENT=graph` work.
- `make scan` passes on all 6 images with the 13 accepted findings (re-run after the proxy became
  a built image).
