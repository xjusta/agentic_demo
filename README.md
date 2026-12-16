# agentic-ai-local

An incident-triage assistant built three ways to teach agentic AI to DevOps engineers, with
**LangGraph as the framework being taught**. Everything runs on one machine: no cloud account,
no credentials to request, nothing exposed beyond `127.0.0.1`.

It answers questions like *"deploy-web failed. Which stage, and how do I roll back?"* with two
tools: `get_pipeline_status` (mocked CI status) and `search_runbooks` (RAG over the markdown
runbooks in `data/corpus/`). The same agent is built three times: a hand-rolled loop, an explicit
LangGraph graph and a one-call prebuilt agent.

This README is the setup and run guide. The concepts are in `docs/`:

| Doc | What it explains |
|---|---|
| [docs/00-agents.md](docs/00-agents.md) | The three agents (loop, graph, prebuilt), the MCP tool server, and what tuning taught us |
| [docs/01-security.md](docs/01-security.md) | The security in place now: the two modes, each layer, Keycloak, secrets, scanning, what is not covered |
| [docs/02-current-flow.md](docs/02-current-flow.md) | Who talks to whom, with which credential: sequence diagrams per mode |
| [docs/03-portability.md](docs/03-portability.md) | What changes on a remote host or Kubernetes, and GPU notes |
| [docs/04-production-next-steps.md](docs/04-production-next-steps.md) | What production would still need |

## Architecture
```
 agent (loop | graph | prebuilt)
   │  MCP over HTTP  (MCP_SERVER_URL), bearer token from Keycloak
   ▼
 mcp-server ──► src/tools ──┬─► get_pipeline_status (mock data)
   (fastmcp)                └─► search_runbooks ──► Qdrant  (VECTOR_DB_URL)
                                        │
 agent ──────────► Ollama (chat)        └─ embeddings ──► Ollama (OLLAMA_BASE_URL)
```
Containers: `ollama`, `ollama-proxy` (Caddy in front of Ollama: plain http in plain mode, TLS and
an API key in secure mode, and in both only the API calls the demo uses; Ollama itself is never
published and sits on a network only the proxy can reach), `vector-db` (Qdrant), `mcp-server`, and in the
default secure mode also `keycloak` (the token issuer). The `agent`
container is optional (Compose profile); the agents also run natively with `uv run`. Both paths
use the same environment variables. In secure mode every arrow is TLS.

## 1. Prerequisites
- Docker with Compose, `uv`, `make`. Your user must be able to use Docker (member of the
  `docker` group).
- Disk: about 6 GB (images plus about 2.3 GB of models).
- RAM: 8 GB or more. Keycloak adds about 550 MiB; on a small machine use plain mode.
- CPU only is fine. On a 16-core machine `llama3.2:3b` generates about 26 tokens/s, and a full
  agent answer takes roughly 2 to 15 s; a laptop with fewer cores is slower. A GPU is optional:
  `make start GPU=true` switches Ollama to it (needs the NVIDIA Container Toolkit inside WSL or
  on the Docker host; tested on an RTX 5070 Ti: the 8 evals take about 5 s instead of 47 s,
  docs/03, "GPU").

## 2. Set up and start
```
make start                 # default: secure mode with Keycloak
make start MODE=plain      # or: plain mode (no TLS, no tokens)
make start GPU=true        # optional: run Ollama on an NVIDIA GPU (default GPU=false, CPU)
```
`make start` does everything, in order:
1. picks the mode: copies `.env.example` (Keycloak) or `.env.plain.example` (plain) to `.env`.
   Without `MODE` it keeps your current `.env`, or uses Keycloak if there is none. It also
   writes the `GPU=` value into `.env`, so the choice sticks across later commands and mode
   switches;
2. `make up`: in secure mode, first creates `secrets/` (dev CA, TLS certificates, Qdrant API
   key, Keycloak client secrets); then builds and starts the services and waits until healthy;
3. `make pull-models`: downloads `llama3.2:3b` and `nomic-embed-text` (about 2.3 GB the first time)
   in a one-off container, the only one with internet access, then checks them against the
   digests pinned in `models.lock`;
4. `make ingest`: chunks, embeds and loads the runbooks into Qdrant.

Each step also runs on its own. Running `make start` again is safe: existing secrets, models and
data are kept. Then check it works:
```
make run Q="Why did build-api fail?"
```

`GPU=true` needs the NVIDIA Container Toolkit on the host; `make up` stops with instructions if
Docker has no `nvidia` runtime. It is independent of the security mode. Install steps for WSL2,
safety notes and measured speed: docs/03, "GPU". Check it worked: `docker compose exec ollama
ollama ps` should say `100% GPU` after a question (the chat model loads on the first request).

## 3. Security modes
| Mode | `MODE=` | File | Use it when |
|---|---|---|---|
| Secure with Keycloak (default) | `keycloak` | `.env.example` | normal use, and any lesson about security: TLS everywhere, the agent gets 5-minute tokens from an identity provider, per-tool scopes, Qdrant API key |
| Plain | `plain` | `.env.plain.example` | learning the agents (docs/00), debugging something that is not security, or a small machine. Plain HTTP, no tokens; OK only because every port binds to 127.0.0.1 |

```
make mode                  # show the current mode
make mode MODE=plain       # switch: stops the stack, swaps .env, starts the new mode
make mode MODE=keycloak    # and back
```
Switching keeps the old `.env` as `.env.bak` and keeps the volumes, so models and vectors are not
downloaded or ingested again. By hand it is `make down`, `cp <file> .env`, `make up`, in that
order (`make down` must still see the old `.env`). What each mode protects, and why:
[docs/01-security.md](docs/01-security.md).

## 4. Run the agents
Three agents, same tools, prompt and evals (what each one teaches: [docs/00-agents.md](docs/00-agents.md)).
Pick one with `AGENT=loop|graph|prebuilt`; the default is `loop`.

| What | Command |
|---|---|
| Ask one question, natively | `make run AGENT=graph Q="Why did build-api fail?"` |
| Same, with the agent in a container | `make run-container AGENT=graph Q="..."` |
| Run the 8 evals | `make eval AGENT=graph` |
| Human approval before each tool call (graph only, natively) | `PYTHONPATH=src uv run python -m agent.graph --approve "Why did build-api fail?"` |

`make` loads `.env` for you; a direct `uv run` does not. Before any direct command, load it once
in that terminal: `set -a; source .env; set +a` (otherwise you get a missing `CHAT_MODEL` error).
Any agent runs directly the same way: `PYTHONPATH=src uv run python -m agent.loop "..."`.
In secure mode the agents fetch their Keycloak tokens themselves, also in a direct `uv run`.

The approval demo pauses before each tool call and asks `Approve? [y/N]`. It needs a keyboard,
so it does not run through `make run-container`.

Optional: `make mcp` runs the MCP tool server natively instead of in its container (stop the
container first, both use port 8000).

## 5. Evals
`evals/questions.jsonl` has 8 questions. A question passes when every expected tool was called
and the answer contains every expected string. It is a smoke test, not a benchmark.

Results with `llama3.2:3b` after tuning the prompt and tool descriptions (docs/00, section 8),
one number per run:

| Agent | Passed |
|---|---|
| loop | 7/8, 5/8 |
| graph | 7/8, 8/8, 8/8 |
| prebuilt | 8/8, 7/8 |

Runs in secure mode with Keycloak tokens land in the same range (docs/01, section 9). Results
vary between runs, so run each agent more than once.

## 6. Tests, checks and supply-chain scan
```
uv run pytest              # 64 tests; the 7 live Keycloak tests skip unless Keycloak is running
make check-config          # compose config for every mode and GPU setting, Dockerfile lint
make secret-scan           # gitleaks over the whole git history
make hooks                 # once per clone: a pre-commit hook that blocks commits adding a secret
                           # (false positive? add `# gitleaks:allow` and a reason on that line)
make sbom && make scan     # SBOM per image to reports/, then a CVE scan (fails on Critical)
```
CI (`.github/workflows/ci.yml`) runs the same commands on every push and pull request.
Accepted scan findings, with reasons and a review date, are in `.grype.yaml` (docs/01, section 5).

## 7. Configuration
Everything is an environment variable, set in `.env` (copied from the mode's file). The files
hold no secret values, only paths to files in `secrets/`.
- Models: `CHAT_MODEL`, `EMBED_MODEL`. Change them, then `make pull-models`; a new model fails
  the check as `NOT PINNED` until you review it and run `make pin-models` (records it in
  `models.lock`, which you commit).
- Limits: every container has memory, CPU and process limits (docs/01, section 6). Ollama's is
  8 GB; raise `OLLAMA_MEM_LIMIT` (and optionally set `OLLAMA_CPUS`) in `.env` for a bigger model.
- Host ports (all on `127.0.0.1`): Ollama **11435** (a native Ollama often owns 11434), Qdrant
  6333, MCP server 8000, Keycloak 8443.

## 8. Troubleshooting
| Symptom | Cause and fix |
|---|---|
| `KeyError: 'CHAT_MODEL'` on a direct `uv run` | `.env` is not loaded: `set -a; source .env; set +a` |
| Connection error to `127.0.0.1:8443` (the token request) | Keycloak is not up: `make up` |
| 401 from the MCP server | `.env` is plain mode but the stack is secure, so no token is sent: `make mode` to check |
| Connection refused, or an https/http mismatch | the stack is down or runs in the other mode: `make mode`, then `make up` |
| TLS or certificate errors after a long break | an expired certificate: `make secrets-status`, then `make up` |
| Model not found | `make pull-models` |
| 401 from the Ollama proxy (port 11435) | no or wrong Ollama key: `.env` needs `OLLAMA_API_KEY_FILE=secrets/ollama_api_key` (copy it from `.env.example`), then `make secrets` and `make up` |
| 403 from the Ollama proxy | the call is not on its allowlist (model management such as pull or delete is blocked on purpose; `make pull-models` uses its own container). A new endpoint: add it to both Caddyfiles in `src/ollama/` |
| `NOT PINNED` or `CHANGED` after `make pull-models` | a new model, or the tag now points to other weights: review, then `make pin-models` |
| Ollama restarts or is killed while answering | it hit its memory limit: raise `OLLAMA_MEM_LIMIT` in `.env`, then `make up` |
| `search_runbooks` returns nothing | `make ingest` |

## 9. State and teardown
Two named volumes hold the only state:
- `ollama-models`: downloaded models (re-download with `make pull-models`)
- `qdrant-data`: vector data (rebuild with `make ingest`)

`make down` stops containers and keeps data. `make clean` stops everything **and deletes both
volumes**. Generated secrets live in `secrets/` (gitignored).

Secret commands (secure mode, details in docs/01 section 4):
```
make secrets-status        # when does each certificate expire?
make secrets               # create what is missing, renew certificates expiring within 30 days
make secrets-rotate        # replace everything and recreate the running containers
```
`make up` runs `make secrets` for you, so certificates are renewed before they expire and the
containers are recreated to load them. If the stack was left down for months, just `make up`.

## Privacy
Published ports bind to `127.0.0.1`. Qdrant's anonymous telemetry is disabled. No LangChain or
LangSmith tracing is configured. Setup downloads images and models; normal use sends nothing out.

## Layout
`src/tools` plain tool functions, `src/rag` ingest and retrieval, `src/mcp_server` the MCP
server, `src/agent` the three agents, `src/security.py` TLS and token settings for the clients,
`src/keycloak` and `src/ollama` image builds (Ollama and its Caddy proxy), `scripts/` (local
secrets, the model check), `models.lock`, `evals/`, `tests/`, `docs/`, `.githooks/` and
`.github/workflows/` (secret scan, CI), `deploy/` (empty placeholder for future Kubernetes
manifests).

## License
MIT, see [LICENSE](LICENSE).
