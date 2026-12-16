# Reference: commands, switches, configuration, troubleshooting

Look things up here. To learn the repo step by step, follow [walkthrough.md](walkthrough.md);
it links here instead of repeating these details. **Keep each fact on this page only:** when a
target, switch, default or port changes, update it here, in the same change.

## Contents

1. [Architecture](#1-architecture)
2. [Prerequisites and installing the tools](#2-prerequisites-and-installing-the-tools)
3. [Set up and start](#3-set-up-and-start)
4. [Security modes](#4-security-modes)
5. [Run the agents](#5-run-the-agents)
6. [Evals](#6-evals)
7. [Tests, checks and supply-chain scan](#7-tests-checks-and-supply-chain-scan)
8. [Every `make` target](#8-every-make-target)
9. [Every switch](#9-every-switch)
10. [Configuration](#10-configuration)
11. [Troubleshooting](#11-troubleshooting)
12. [State and teardown](#12-state-and-teardown)
13. [Repository layout](#13-repository-layout)

## 1. Architecture

```
 agent (loop | graph | prebuilt)
   │  MCP over HTTP  (MCP_SERVER_URL), bearer token from Keycloak
   ▼
 mcp-server ──► src/tools ──┬─► get_pipeline_status (mock data)
   (fastmcp)                └─► search_runbooks ──► Qdrant  (VECTOR_DB_URL)
                                        │
 agent ──────────► Ollama (chat)        └─ embeddings ──► Ollama (OLLAMA_BASE_URL)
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
[02-current-flow.md](02-current-flow.md).

## 2. Prerequisites and installing the tools

**Platform: Linux, or Windows through WSL2.** This is a Linux-based demo. Tested on WSL2 with
Ubuntu 24.04 and Docker Engine 28.5, installed inside WSL. Any recent Linux with Docker should
work. macOS and plain Windows (PowerShell or cmd) are not supported: the Makefile and the
commands in the guides use bash and GNU tools (for example GNU `sed -i`).

### What you need

| Need | Why |
|---|---|
| Docker Engine with the Compose plugin | runs all the services |
| `uv` 0.13.16 or newer | Python package manager; installs the pinned Python (`.python-version`) and libraries itself |
| `make`, `git`, `curl`, `python3` | run the targets, get the code; `curl` and `python3` are used in the walkthrough's exercises |
| Disk: about 6 GB | images plus about 2.3 GB of models |
| RAM: 8 GB or more for Docker | Keycloak adds about 550 MiB; on a small machine use plain mode |
| CPU: any; GPU optional | see "Speed" below |

You don't need to install Python for the project: uv downloads the exact version. The system
`python3` is only used for small one-liners in the walkthrough.

### Step 1 (Windows only): WSL2

Skip this on Linux.

1. In PowerShell **as Administrator**:
   ```
   wsl --install -d Ubuntu-24.04
   ```
   Restart when asked, then open "Ubuntu 24.04" from the Start menu and create a user.
   Microsoft's guide: https://learn.microsoft.com/en-us/windows/wsl/install
2. **Memory.** By default WSL gets half of the machine's RAM; on a 16 GB laptop that is 8 GB,
   just enough. To give it more, create `C:\Users\<you>\.wslconfig`:
   ```
   [wsl2]
   memory=12GB
   ```
   then run `wsl --shutdown` in PowerShell and reopen Ubuntu. Check with `free -g` inside WSL.
3. **systemd** must be on (Docker Engine needs it). Ubuntu 24.04 from `wsl --install` has it on;
   check that `/etc/wsl.conf` contains:
   ```
   [boot]
   systemd=true
   ```
   If you had to add it, run `wsl --shutdown` and reopen Ubuntu.
4. **Work inside the Linux file system**, for example `~/projects`, never under `/mnt/c/...`.
   On `/mnt/c` file permissions don't work (the secret files need them) and everything is much
   slower.

From here on, every command runs in the Ubuntu (WSL) terminal.

### Step 2: Docker Engine and Compose

Follow Docker's guide for your distribution; for Ubuntu (also in WSL):
https://docs.docker.com/engine/install/ubuntu/ . At the time of writing it is:
```
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
  https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Then let your user run Docker without `sudo`, and check:
```
sudo usermod -aG docker $USER
newgrp docker                  # or log out and in again (in WSL: close and reopen the terminal)
docker run --rm hello-world
docker compose version
```

Being in the `docker` group is equivalent to root on this machine. That is normal for a
development machine, but don't do it on a shared server.

**Docker Desktop instead?** It also works, with "WSL integration" switched on for your Ubuntu
distribution (Settings, Resources, WSL integration). Use one or the other, not both: two Docker
daemons fight over the same `docker` command.

### Step 3: make, git, curl, python3

Usually already there on Ubuntu; install any that is missing:
```
sudo apt-get install -y make git curl python3
```

### Step 4: uv

```
curl -LsSf https://astral.sh/uv/0.13.16/install.sh | sh
```
Open a new terminal (the installer adds `~/.local/bin` to your `PATH`), then check with
`uv --version`. Already have an older uv: `uv self update`. Read a script before you pipe it
into `sh` if you are unsure; uv's other install options: https://docs.astral.sh/uv/ .

### Step 5 (optional): NVIDIA GPU

Only with an NVIDIA card. On WSL, install the normal Windows NVIDIA driver (never a Linux driver
inside WSL), then the NVIDIA Container Toolkit inside WSL. Steps and checks:
[03-portability.md](03-portability.md), "GPU". Without it, use the default `GPU=false`.

### Check everything

```
docker --version && docker compose version && docker run --rm hello-world > /dev/null && echo "docker ok"
uv --version
make --version | head -1
git --version
free -g                        # "total" on the Mem line: 8 or more
df -h ~                        # 6 GB or more free
```

### Speed

CPU only is fine. On a 16-core machine `llama3.2:3b` generates about 26 tokens/s, and a full
agent answer takes roughly 2 to 15 s; a laptop with fewer cores is slower. With a GPU
(`make start GPU=true`; tested on an RTX 5070 Ti) the 8 evals take about 5 s instead of 47 s.

## 3. Set up and start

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
data are kept. Check it works: `make run Q="Why did build-api fail?"`.

`GPU=true` needs the NVIDIA Container Toolkit on the host; `make up` stops with instructions if
Docker has no `nvidia` runtime. It is independent of the security mode. Install steps for WSL2,
safety notes and measured speed: [03-portability.md](03-portability.md), "GPU". Check it worked:
`docker compose exec ollama ollama ps` should say `100% GPU` after a question (the chat model
loads on the first request).

## 4. Security modes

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
[01-security.md](01-security.md).

## 5. Run the agents

The same agent, built three ways, with the same tools, prompt, iteration limit and evals. What
each one teaches: [00-agents.md](00-agents.md).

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

## 6. Evals

`evals/questions.jsonl` has 8 questions. A question passes when every expected tool was called
and the answer contains every expected string. It is a smoke test, not a benchmark.

Results with `llama3.2:3b` after tuning the prompt and tool descriptions
([00-agents.md](00-agents.md), section 8), one number per run:

| Agent | Passed |
|---|---|
| loop | 7/8, 5/8 |
| graph | 7/8, 8/8, 8/8 |
| prebuilt | 8/8, 7/8 |

Runs in secure mode with Keycloak tokens land in the same range ([01-security.md](01-security.md),
section 9). Results vary between runs, so run each agent more than once.

## 7. Tests, checks and supply-chain scan

```
uv run pytest              # unit tests; the 7 live Keycloak tests skip unless Keycloak is running
make check-config          # compose config for every mode and GPU setting, Dockerfile lint
make secret-scan           # gitleaks over the whole git history
make hooks                 # once per clone: a pre-commit hook that blocks commits adding a secret
                           # (false positive? add `# gitleaks:allow` and a reason on that line)
make sbom && make scan     # SBOM per image to reports/, then a CVE scan (fails on Critical)
```

None of these needs the stack running. CI (`.github/workflows/ci.yml`) runs the same commands on
every push and pull request. Accepted scan findings, with reasons and a review date, are in
`.grype.yaml` ([01-security.md](01-security.md), section 5).

## 8. Every `make` target

| Target | What it does | Switches |
|---|---|---|
| `make start` | everything: mode, services, models, data | `MODE`, `GPU` |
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
| `make check-config` | validates Compose files for every mode and GPU setting, lints Dockerfiles | |
| `make secret-scan` | scans the git history for secrets | |
| `make hooks` | installs the pre-commit secret scan | |
| `make sbom` | writes an SBOM per image to `reports/` | |
| `make scan` | CVE scan of the SBOMs | `SCAN_FAIL_ON` |
| `make clean` | stops everything and deletes the volumes | |

## 9. Every switch

Set a switch on the command line (`make run AGENT=graph`), or as a line in `.env` to keep it.

| Switch | Values | Default | Used by |
|---|---|---|---|
| `MODE` | `plain`, `keycloak` | current `.env`, else `keycloak` | `start`, `mode` |
| `GPU` | `true`, `false` | `false` | `start`, `mode`, `up`; kept in `.env` |
| `AGENT` | `loop`, `graph`, `prebuilt` | `loop` | `run`, `run-container`, `eval` |
| `Q` | any question, in quotes | a built-in question | `run`, `run-container` |
| `APPROVE` | `true` | off | `run` with `AGENT=graph`: asks before every tool call |
| `CHAT_MODEL` | an Ollama model tag | `llama3.2:3b` | the agents, `pull-models` |
| `EMBED_MODEL` | an Ollama embedding model | `nomic-embed-text` | RAG, `pull-models`; run `make ingest` after a change |
| `OLLAMA_MEM_LIMIT` | a Docker memory size | `8g` | the `ollama` container |
| `OLLAMA_CPUS` | number of CPUs | `0` (no limit) | the `ollama` container |
| `SCAN_FAIL_ON` | `negligible`, `low`, `medium`, `high`, `critical` | `critical` | `scan` |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING` | `INFO` | `ingest`, `mcp` |

Without `make`, the graph agent's `--approve` flag does what `APPROVE=true` does
([section 5](#5-run-the-agents)).

## 10. Configuration

Everything is an environment variable, set in `.env` (copied from the mode's file). The files
hold no secret values, only paths to files in `secrets/`.
- **Models:** `CHAT_MODEL`, `EMBED_MODEL`. Change them, then `make pull-models`; a new model fails
  the check as `NOT PINNED` until you review it and run `make pin-models` (records it in
  `models.lock`, which you commit).
- **Limits:** every container has memory, CPU and process limits ([01-security.md](01-security.md),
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
  ([01-security.md](01-security.md), "Python 3.14").

## 11. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `KeyError: 'CHAT_MODEL'` on a direct `uv run` | `.env` is not loaded: `set -a; source .env; set +a` |
| Connection error to `127.0.0.1:8443` (the token request) | Keycloak is not up: `make up` |
| 401 from the MCP server | `.env` is plain mode but the stack is secure, so no token is sent: `make mode` to check |
| Connection refused, or an https/http mismatch | the stack is down or runs in the other mode: `make mode`, then `make up` |
| TLS or certificate errors after a long break | an expired certificate: `make secrets-status`, then `make up` |
| `CERTIFICATE_VERIFY_FAILED: Missing Authority Key Identifier` | certificates from before the Python 3.14 move: `make up` re-issues them |
| Model not found | `make pull-models` |
| 401 from the Ollama proxy (port 11435) | no or wrong Ollama key: `.env` needs `OLLAMA_API_KEY_FILE=secrets/ollama_api_key` (copy it from `.env.example`), then `make secrets` and `make up` |
| 403 from the Ollama proxy | the call is not on its allowlist (model management such as pull or delete is blocked on purpose; `make pull-models` uses its own container). A new endpoint: add it to both Caddyfiles in `src/ollama/` |
| `NOT PINNED` or `CHANGED` after `make pull-models` | a new model, or the tag now points to other weights: review, then `make pin-models` |
| Ollama restarts or is killed while answering | it hit its memory limit: raise `OLLAMA_MEM_LIMIT` in `.env`, then `make up` |
| `search_runbooks` returns nothing | `make ingest` |
| Image build fails with `No interpreter found for Python 3.x.y` | `.python-version` and the base image disagree: see [section 10](#10-configuration), "Python" |

## 12. State and teardown

Two named volumes hold the only state:
- `ollama-models`: downloaded models (re-download with `make pull-models`)
- `qdrant-data`: vector data (rebuild with `make ingest`)

`make down` stops containers and keeps data. `make clean` stops everything **and deletes both
volumes**. Generated secrets live in `secrets/` (gitignored).

Secret commands (secure mode, details in [01-security.md](01-security.md), section 4):
```
make secrets-status        # when does each certificate expire?
make secrets               # create what is missing, renew certificates expiring within 30 days
make secrets-rotate        # replace everything and recreate the running containers
```

`make up` runs `make secrets` for you, so certificates are renewed before they expire and the
containers are recreated to load them. If the stack was left down for months, just `make up`.

## 13. Repository layout

| Path | What is in it |
|---|---|
| `src/tools/` | the two tools as plain Python functions |
| `src/rag/` | ingest and retrieval, the prompt-injection tripwire |
| `src/mcp_server/` | the MCP server |
| `src/agent/` | the three agents |
| `src/security.py` | TLS and token settings for the clients |
| `src/keycloak/`, `src/ollama/` | image builds (Keycloak, Ollama and its Caddy proxy) |
| `scripts/` | local secrets, the model check |
| `data/corpus/` | the runbooks |
| `evals/` | eval questions and runner |
| `tests/` | unit tests |
| `docs/` | concepts and this reference |
| `.githooks/`, `.github/workflows/` | pre-commit secret scan, CI |
| `deploy/` | empty placeholder for future Kubernetes manifests |
| `models.lock` | pinned model digests |
