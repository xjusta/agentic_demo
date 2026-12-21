# Reference: commands, switches, configuration

Look things up here. To learn the repo step by step, follow the [course](../course/README.md);
it links here instead of repeating these details. **Keep each fact on this page only:** when a
target, switch, default or port changes, update it here, in the same change.

Also in this folder: [troubleshooting](troubleshooting.md), the [glossary](glossary.md) and the
[tech stack](tech-stack.md) (what each piece of software is).
Installing the tools is [course Part 0](../course/00-prerequisites.md).

## Contents

- [Architecture](#architecture)
- [Set up and start](#set-up-and-start)
- [Security modes](#security-modes)
- [Run the agents](#run-the-agents)
- [Evals](#evals)
- [Tests, checks and supply-chain scan](#tests-checks-and-supply-chain-scan)
- [Every `make` target](#every-make-target)
- [Every switch](#every-switch)
- [Configuration](#configuration)
- [State and teardown](#state-and-teardown)
- [Repository layout](#repository-layout)

## Architecture

```
 agent (loop | graph | prebuilt)
   │  MCP over HTTP  (MCP_SERVER_URL), bearer token from Keycloak
   ▼
 mcp-server ──► src/tools ──┬─► get_pipeline_status (mock data)
   (fastmcp)                └─► search_runbooks ──► Qdrant  (VECTOR_DB_URL)
                                        │
 agent ──────────► model API (chat)     └─ embeddings ──► model API
                   (LLM_BASE_URL: OpenAI-compatible /v1, served by Ollama via ollama-proxy)
```

| Container | Role |
|---|---|
| `ollama` | runs the models. Never published: it sits on a network only the proxy can reach |
| `ollama-proxy` | Caddy in front of Ollama: plain http in plain mode, TLS and an API key in secure mode, and in both only the API calls the demo uses |
| `vector-db` | Qdrant, the vector database |
| `mcp-server` | the tools over MCP (fastmcp) |
| `keycloak` | secure mode only: issues the agent's tokens |
| `agent` | optional (Compose profile `agent`); the agents also run natively with `uv run`, using the same environment variables |

In secure mode every arrow is TLS. Who talks to whom, with which credential:
[request flows](../deep-dives/request-flows.md).
The full picture (host, networks, volumes, OAuth, start order): the
[README's architecture section](../../README.md#architecture).

## Set up and start

```
make start                 # default: secure mode with Keycloak
make start MODE=plain      # or: plain mode (no TLS, no tokens)
make start GPU=true        # optional: run Ollama on an NVIDIA GPU (default GPU=false, CPU)
```

`make start` does everything, in order:
1. Picks the mode: copies `.env.example` (Keycloak) or `.env.plain.example` (plain) to `.env`.
   Without `MODE` it keeps your current `.env`, or uses Keycloak if there is none. It also
   writes the `GPU=` value into `.env`, so the choice sticks across later commands and mode
   switches.
2. `make up`: in secure mode, first creates `secrets/` (dev CA, TLS certificates, Qdrant API
   key, Keycloak client secrets); then builds and starts the services and waits until healthy.
3. `make pull-models`: downloads `llama3.2:3b` and `nomic-embed-text` (about 2.3 GB the first
   time) in a one-off container, the only one with internet access, then checks them against
   the digests pinned in `models.lock`.
4. `make ingest`: chunks, embeds and loads the runbooks into Qdrant.

Each step also runs on its own. Running `make start` again is safe: existing secrets, models and
data are kept. Check it works: `make doctor`, then `make run Q="Why did build-api fail?"`.

`GPU=true` needs the NVIDIA Container Toolkit on the host; `make up` stops with instructions if
Docker has no `nvidia` runtime. It is independent of the security mode. Install steps for WSL2,
safety notes and measured speed: [portability, "GPU"](../deep-dives/portability.md#gpu-a-switch-is-built-and-tested-on-one-machine). Check it worked:
`docker compose exec ollama ollama ps` should say `100% GPU` after a question (the chat model
loads on the first request).

## Security modes

| Mode | `MODE=` | File | Use it when |
|---|---|---|---|
| Secure with Keycloak (default) | `keycloak` | `.env.example` | normal use, and any lesson about security: TLS everywhere, the agent gets 5-minute tokens from an identity provider, per-tool scopes, Qdrant API key |
| Plain | `plain` | `.env.plain.example` | learning the agents, debugging something that is not security, or a small machine. Plain HTTP, no tokens; OK only because every port binds to 127.0.0.1 |

```
make mode                  # show the current mode
make mode MODE=plain       # switch: stops the stack, swaps .env, starts the new mode
make mode MODE=keycloak    # and back
```

Switching keeps the old `.env` as `.env.bak` and keeps the volumes, so models and vectors are not
downloaded or ingested again. By hand it is `make down`, `cp <file> .env`, `make up`, in that
order (`make down` must still see the old `.env`). What each mode protects, and why:
[security](../deep-dives/security.md).

## Run the agents

The same agent, built three ways, with the same tools, prompt, iteration limit and evals. What
each one teaches: [agents](../deep-dives/agents.md).

| `AGENT=` | File | How it is built | Use it to |
|---|---|---|---|
| `loop` (default) | `src/agent/loop.py` | a plain `for` loop, no framework | see what an agent is; debug when a framework agent misbehaves |
| `graph` | `src/agent/graph.py` | an explicit LangGraph graph (nodes and edges) | learn LangGraph; add your own steps, such as approval |
| `prebuilt` | `src/agent/prebuilt.py` | one call, `create_agent(...)`, builds the graph for you | write an ordinary agent with the least code |

Every agent is used the same way; only `AGENT=` changes:

| What | `loop` | `graph` | `prebuilt` |
|---|---|---|---|
| Ask one question | `make run Q="..."` | `make run AGENT=graph Q="..."` | `make run AGENT=prebuilt Q="..."` |
| Same, agent in a container | `make run-container Q="..."` | `make run-container AGENT=graph Q="..."` | `make run-container AGENT=prebuilt Q="..."` |
| Run the 8 evals | `make eval` | `make eval AGENT=graph` | `make eval AGENT=prebuilt` |
| Approve each tool call first | not available | `make run AGENT=graph APPROVE=true Q="..."` | not available |

- `make run` without `AGENT=` runs `loop`; without `Q=` it asks a built-in question. An unknown
  `AGENT` stops with the list of valid names.
- Every run prints `tools: [...]` (the tools the agent called, in order) and then the answer.
- `APPROVE=true` pauses before each tool call and asks `Approve? [y/N]`. It needs a keyboard, so
  it works with `make run` only, not with `make run-container` or `make eval`.
- In secure mode every agent fetches its own Keycloak token, natively and in a container.

Without `make`: `make` loads `.env` for you, a direct command does not. Load it once in that
terminal with `set -a; source .env; set +a` (otherwise you get a missing `CHAT_MODEL` error), then
`PYTHONPATH=src uv run python -m agent.<loop|graph|prebuilt> "question"`. The graph agent takes
`--approve` before the question.

Optional: `make mcp` runs the MCP tool server natively instead of in its container (stop the
container first, both use port 8000).

Two warnings are expected and harmless: `LangChainBetaWarning` (the MCP client is marked beta)
and Qdrant's `Failed to obtain server version`.

## Evals

`evals/questions.jsonl` has 8 questions. A question passes when every expected tool was called
and the answer contains every expected string. It is a smoke test, not a benchmark.

Results with `llama3.2:3b` after tuning the prompt and tool descriptions
([agents](../deep-dives/agents.md), section 8), one number per run, over the OpenAI-compatible
API at temperature 0.8 (secure mode, CPU, 2026-12-20):

| Agent | Passed |
|---|---|
| loop | 7/8, 6/8 |
| graph | 7/8, 5/8, 8/8, 7/8, 7/8 |
| prebuilt | 8/8, 7/8 |

Plain mode, same day: loop 7/8, 7/8; graph 5/8, 7/8; prebuilt 7/8, 7/8.

Before the move to that API (Ollama's own API): loop 7/8, 5/8; graph 7/8, 8/8, 8/8; prebuilt
8/8, 7/8. The same range.

Runs in secure mode with Keycloak tokens land in the same range ([security](../deep-dives/security.md),
section 9). Results vary between runs, so run each agent more than once.

## Tests, checks and supply-chain scan

```
uv run pytest              # unit tests; the 7 live Keycloak tests skip unless Keycloak is running
make lint                  # ruff: lint and format check (fix: uv run ruff check --fix . && uv run ruff format .)
make check-config          # compose config for every mode and GPU setting, Dockerfile lint
make secret-scan           # gitleaks over the whole git history
make hooks                 # once per clone: turns on the hooks in .pre-commit-config.yaml, so a
                           # commit that adds a secret is refused (false positive? add
                           # `# gitleaks:allow` and a reason on that line)
uv run pre-commit run      # run the hooks now, on what is staged
make sbom && make scan     # SBOM per image to reports/, then a CVE scan (fails on Critical)
```

None of these needs the stack running. CI (`.github/workflows/ci.yml`) runs the same commands on
every pull request. `make sbom`/`make scan` (the `supply-chain` job, about 8 minutes) run only
when the PR changes an image input: `src/`, `evals/`, `compose*.yaml`, `pyproject.toml`, `uv.lock`,
`.python-version`, `.dockerignore`, `.grype.yaml`, the `Makefile` or the workflow itself. Otherwise
the job shows as skipped, which the required check counts as passed. Accepted scan findings, with reasons and a review date, are in
`.grype.yaml` ([security](../deep-dives/security.md), section 5).

## Every `make` target

| Target | What it does | Switches |
|---|---|---|
| `make` or `make help` | lists the targets; a bare `make` never starts anything | |
| `make start` | everything: mode, services, models, data | `MODE`, `GPU` |
| `make doctor` | checks the setup in course order and prints the next fix; changes nothing | |
| `make mode` | shows the mode; with `MODE=`, switches to it | `MODE`, `GPU` |
| `make up` | builds and starts the services, waits until healthy (runs `make secrets` first in secure mode) | |
| `make down` | stops the containers, keeps the data | |
| `make pull-models` | downloads the models, checks `models.lock` | `CHAT_MODEL`, `EMBED_MODEL` |
| `make pin-models` | records the installed models in `models.lock` | |
| `make ingest` | loads `data/corpus/` into Qdrant (replaces what was there) | |
| `make run` | asks one agent one question | `AGENT`, `Q`, `APPROVE` |
| `make run-container` | the same, with the agent in a container | `AGENT`, `Q` |
| `make eval` | runs the 8 eval questions | `AGENT` |
| `make mcp` | runs the tool server natively (stop its container first) | |
| `make gpu-check` | fails early if `GPU=true` but Docker has no NVIDIA runtime | `GPU` |
| `make secrets` | creates missing secrets, renews certificates expiring within 30 days | |
| `make secrets-status` | shows when each certificate expires (exit 1 if one needs renewal) | |
| `make secrets-rotate` | replaces every secret and certificate, recreates the running containers | |
| `make lint` | lint and format check of the Python code (ruff) | |
| `make check-config` | validates Compose files for every mode and GPU setting, lints Dockerfiles | |
| `make secret-scan` | scans the git history for secrets | |
| `make hooks` | once per clone: `pre-commit install`, which turns on the hooks in `.pre-commit-config.yaml` (a secret scan of every commit) | |
| `make sbom` | writes an SBOM per image to `reports/` | |
| `make scan` | CVE scan of the SBOMs | `SCAN_FAIL_ON` |
| `make clean` | stops everything and deletes the volumes | |
| `make reset` | back to a fresh clone: also deletes the images, `.env`, `secrets/`, `.venv`, `reports/` and the git hooks; asks first | `YES` |

## Every switch

Set a switch on the command line (`make run AGENT=graph`), or as a line in `.env` to keep it.

| Switch | Values | Default | Used by |
|---|---|---|---|
| `MODE` | `plain`, `keycloak` | current `.env`, else `keycloak` | `start`, `mode` |
| `GPU` | `true`, `false` | `false` | `start`, `mode`, `up`; kept in `.env` |
| `AGENT` | `loop`, `graph`, `prebuilt` | `loop` | `run`, `run-container`, `eval` |
| `Q` | any question, in quotes | a built-in question | `run`, `run-container` |
| `APPROVE` | `true` | off | `run` with `AGENT=graph`: asks before every tool call |
| `CHAT_MODEL` | a model name the model API serves (with Ollama: a model tag) | `llama3.2:3b` | the agents, `pull-models` |
| `LLM_BASE_URL` | an OpenAI-compatible API's URL, ending in `/v1` | the proxy, `http(s)://127.0.0.1:11435/v1` | the agents, RAG |
| `LLM_API_KEY_FILE` | a file holding that API's key | plain: none; secure: `secrets/ollama_api_key` | the agents, RAG |
| `LLM_TEMPERATURE` | a number, 0 = least random | `0.8` | the agents |
| `EMBED_MODEL` | an Ollama embedding model | `nomic-embed-text` | RAG, `pull-models`; run `make ingest` after a change |
| `OLLAMA_MEM_LIMIT` | a Docker memory size | `8g` | the `ollama` container |
| `OLLAMA_CPUS` | number of CPUs | `0` (no limit) | the `ollama` container |
| `SCAN_FAIL_ON` | `negligible`, `low`, `medium`, `high`, `critical` | `critical` | `scan` |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING` | `INFO` | `ingest`, `mcp` |

Without `make`, the graph agent's `--approve` flag does what `APPROVE=true` does
([run the agents](#run-the-agents)).

## Configuration

Everything is an environment variable, set in `.env` (copied from the mode's file). The files
hold no secret values, only paths to files in `secrets/`.
- **The model API:** the agents and RAG reach the model only through the OpenAI-compatible API
  (`src/llm.py`): `LLM_BASE_URL`, `LLM_API_KEY_FILE`, `LLM_TEMPERATURE`. Pointing them at vLLM or
  a hosted API is a change here and, for the `mcp-server` and `agent` containers, in the Compose
  files, not in code
  ([course Part 13](../course/13-from-demo-to-real-work.md#step-133-what-changes)).
  `OLLAMA_BASE_URL` and `OLLAMA_API_KEY_FILE` are Ollama's own API, used only by the model pin
  check and `make doctor`.
- **Models:** `CHAT_MODEL`, `EMBED_MODEL`. Change them, then `make pull-models`; a new model fails
  the check as `NOT PINNED` until you review it and run `make pin-models` (records it in
  `models.lock`, which you commit).
- **Limits:** every container has memory, CPU and process limits ([security](../deep-dives/security.md),
  section 6). Ollama's is 8 GB; raise `OLLAMA_MEM_LIMIT` (and optionally set `OLLAMA_CPUS`) in
  `.env` for a bigger model, then `make up`.
- **Host ports** (all on `127.0.0.1`):

  | Port | Service |
  |---|---|
  | 11435 | model proxy (`ollama-proxy`); not 11434, which a native Ollama often owns |
  | 6333 | Qdrant |
  | 8000 | MCP tool server |
  | 8443 | Keycloak (secure mode) |

- **Python:** `.python-version` pins the exact version for local runs, CI and the images. To
  update, change it together with the base-image digest in both Dockerfiles (and uv, if it does
  not know the new version yet); a mismatch fails the image build
  ([security](../deep-dives/security.md), "Python 3.14").

## State and teardown

Two named volumes hold the only state:
- `ollama-models`: downloaded models (re-download with `make pull-models`)
- `qdrant-data`: vector data (rebuild with `make ingest`)

`make down` stops containers and keeps data. `make clean` stops everything **and deletes both
volumes**. Generated secrets live in `secrets/` (gitignored).

`make reset` goes further: back to a freshly cloned folder, so the next `make start` is a
newcomer's first run (useful to try the course as a new user would). On top of `make clean` it
deletes every image this repo built or pulled (base images and scanners included), `.env` and
`.env.bak`, `secrets/`, `.venv`, `reports/`, the caches (`.cache/`, `.pytest_cache/`, `.ruff_cache/`)
and the git hooks. It lists all of that
and asks you to type `yes` (`YES=1` skips the question). It keeps your code, Docker, uv and
Python, and uv's download cache (`uv cache clean` empties that). Then start again at
[Part 1](../course/01-setup.md).

Secret commands (secure mode, details in [security](../deep-dives/security.md), section 4):
```
make secrets-status        # when does each certificate expire?
make secrets               # create what is missing, renew certificates expiring within 30 days
make secrets-rotate        # replace everything and recreate the running containers
```

`make up` runs `make secrets` for you, so certificates are renewed before they expire and the
containers are recreated to load them. If the stack was left down for months, just `make up`.

## Repository layout

| Path | What is in it |
|---|---|
| `src/tools/` | the two tools as plain Python functions |
| `src/rag/` | ingest and retrieval, the prompt-injection tripwire |
| `src/mcp_server/` | the MCP server |
| `src/agent/` | the three agents |
| `src/llm.py` | how every part reaches the model: URL, key, temperature (OpenAI-compatible API) |
| `src/security.py` | TLS and token settings for the clients |
| `src/keycloak/`, `src/ollama/` | image builds (Keycloak, Ollama and its Caddy proxy) |
| `scripts/` | local secrets, the model check, `make doctor` |
| `data/corpus/` | the runbooks |
| `evals/` | eval questions and runner |
| `tests/` | unit tests |
| `docs/course/` | the course, numbered parts 00 to 14 |
| `docs/deep-dives/` | design, security and production details behind the parts |
| `docs/reference/` | this page, troubleshooting, glossary, tech stack |
| `.pre-commit-config.yaml`, `.github/workflows/` | git hooks (secret scan and ruff before each commit), CI |
| `.github/CODEOWNERS` | who must approve a pull request |
| `README.md`, `ROADMAP.md`, `CONTRIBUTING.md`, `SECURITY.md` | the map, what's next, how to contribute, how to report a vulnerability |
| `models.lock` | pinned model digests |
