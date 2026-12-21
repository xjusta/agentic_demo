# Troubleshooting

**First run `make doctor`.** It checks the setup in course order (configuration, containers,
models, runbooks, tool server) and stops at the first problem, with the command that fixes it.
It changes nothing. If it says `All good` and something still fails, find the symptom here.

## Installing (Part 0)

| Symptom | Cause and fix |
|---|---|
| `permission denied ... /var/run/docker.sock` | your user isn't in the `docker` group yet: `sudo usermod -aG docker $USER`, then close and reopen the terminal ([Step 0.2](../course/00-prerequisites.md#step-02-docker-engine-and-compose)) |
| `Cannot connect to the Docker daemon` | Docker isn't running: `sudo systemctl start docker`. On WSL, check that systemd is on ([Step 0.1](../course/00-prerequisites.md#step-01-windows-only-wsl2)) |
| `uv: command not found` right after installing it | open a new terminal: the installer added `~/.local/bin` to `PATH` |
| `free -g` shows less than 8 on WSL | give WSL more memory in `.wslconfig` ([Step 0.1](../course/00-prerequisites.md#step-01-windows-only-wsl2)) |
| Permission errors on `secrets/`, or everything is very slow, on WSL | the repo is under `/mnt/c/...`: clone it again under `~/` ([Step 1.1](../course/01-setup.md#step-11-get-the-code)) |

## Running

| Symptom | Cause and fix |
|---|---|
| `Missing environment variable LLM_BASE_URL`, or `make doctor` says your .env is older | the `.env` was copied before the switch to the OpenAI-compatible API: `make mode MODE=plain` (or `MODE=keycloak`) copies the current settings and keeps the old file as `.env.bak` |
| `KeyError: 'CHAT_MODEL'` on a direct `uv run` | `.env` is not loaded: `set -a; source .env; set +a` |
| Connection error to `127.0.0.1:8443` (the token request) | Keycloak is not up: `make up` |
| 401 from the MCP server | `.env` is plain mode but the stack is secure, so no token is sent: `make mode` to check |
| Connection refused, or an https/http mismatch | the stack is down or runs in the other mode: `make mode`, then `make up` |
| TLS or certificate errors after a long break | an expired certificate: `make secrets-status`, then `make up` |
| `CERTIFICATE_VERIFY_FAILED: Missing Authority Key Identifier` | certificates from before the Python 3.14 move: `make up` re-issues them |
| Model not found | `make pull-models` |
| 401 from the Ollama proxy (port 11435) | no or wrong Ollama key: `.env` needs `OLLAMA_API_KEY_FILE=secrets/ollama_api_key` (copy it from `.env.example`), then `make secrets` and `make up` |
| 403 from the Ollama proxy | the call is not on its allowlist: only the OpenAI-compatible `/v1/chat/completions`, `/v1/embeddings`, `/v1/models`, plus `/api/tags` and `/api/version`. Ollama's own `/api/chat` and model management (pull, delete, ...) are blocked on purpose; `make pull-models` uses its own container. A new endpoint: add it to both Caddyfiles in `src/ollama/` |
| `NOT PINNED` or `CHANGED` after `make pull-models` | a new model, or the tag now points to other weights: review, then `make pin-models` |
| `ollama-proxy` turns `unhealthy` about 20 minutes after a start, in secure mode | a checkout from before `init: true` was added to the proxy: its https healthcheck left a zombie process every 5 s until the process limit was full. `git pull`, then `make up` |
| Ollama restarts or is killed while answering | it hit its memory limit: raise `OLLAMA_MEM_LIMIT` in `.env`, then `make up` |
| `search_runbooks` returns nothing | `make ingest` |
| A commit is refused with `gitleaks ... Failed` | the hook found something that looks like a secret; it prints the file and line. A real secret: remove it, keep it in `secrets/` (git ignores it). A fake one in a test: add a `gitleaks:allow` comment on that line, with a reason, and stage it again |
| A commit is refused with `ruff ... Failed` and `files were modified by this hook` | ruff fixed or reformatted the Python you staged. Look at the change (`git diff`), `git add` it, and commit again. A finding it can't fix prints the file and line: fix it by hand |
| A commit fails with `Cannot connect to the Docker daemon` | the commit hook runs gitleaks in Docker: start Docker. Only if you must commit now: `git commit -n` (CI still scans the pull request) |
| `make hooks` says ``Cowardly refusing to install hooks with `core.hooksPath` set`` | another tool set `core.hooksPath`: `git config --unset core.hooksPath` (check `git config --show-origin core.hooksPath` first), then `make hooks` |
| `git commit` says `` `pre-commit` not found `` | `.venv` is missing or was rebuilt elsewhere: `uv sync`, then `make hooks` |
| Image build fails with `No interpreter found for Python 3.x.y` | `.python-version` and the base image disagree: see [commands: configuration](commands.md#configuration), "Python" |

Not listed? Check the mode with `make mode`: most errors come from a `.env` for one mode and a
stack running in the other. Then see the [reference](commands.md).
