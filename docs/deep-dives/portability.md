# Portability: what moves where

> **Deep dive**, optional. Best read after [Part 13](../course/13-from-demo-to-real-work.md). [Back to the course](../course/README.md)

The goal: the same code runs on one laptop, on a remote host, and on Kubernetes, with only
configuration changing.

## How it is built that way
- One process per container. Every service is configured only by environment variables:
  `LLM_BASE_URL`, `VECTOR_DB_URL`, `MCP_SERVER_URL`, `CHAT_MODEL`, `EMBED_MODEL`, `LOG_LEVEL`.
- No hostname is hardcoded. `src/rag` fails with a clear message if a variable is missing.
- Services find each other by name (`http://ollama-proxy:8080` in Compose). A Kubernetes Service name
  or a remote hostname is the same kind of change: a new value for the variable.
- Published ports bind to `127.0.0.1` only. Nothing listens on `0.0.0.0` on the host.
- Images are pinned by digest; Python deps are pinned in `uv.lock`.
- Every container runs as non-root with a read-only root filesystem where practical (Ollama,
  Qdrant, Caddy, the MCP server, the agent, Keycloak).
- **The model server is configuration too.** The agents and RAG use the OpenAI-compatible API
  (`src/llm.py`, `LLM_BASE_URL`), which Ollama, vLLM and most hosted APIs serve. Only the
  Ollama-specific jobs (model pin check, `make doctor`) use Ollama's own API, through
  `OLLAMA_BASE_URL`. See [course Part 13](../course/13-from-demo-to-real-work.md#step-133-what-changes).

## State (the only state in the repo)
| Volume | Mount | Contents | Rebuild |
|---|---|---|---|
| `ollama-models` | `/models` | downloaded models | `make pull-models` (about 2.3 GB) |
| `qdrant-data` | `/qdrant/storage` | vector collections | `make ingest` (seconds) |

`make clean` deletes both. Docker keeps them under `/var/lib/docker/volumes/` (root-only).

## Compose -> remote host -> Kubernetes
| | Compose (now) | Remote host | Kubernetes (later) |
|---|---|---|---|
| Service discovery | Compose service names | DNS names in the env vars | Service names |
| Models | named volume | volume or disk on that host | PVC |
| Qdrant data | named volume | volume | PVC / StatefulSet |
| Health | container healthchecks | same endpoints | readiness / liveness probes on `/healthz` |
| Auth | JWT from Keycloak, TLS, Ollama key at its proxy (default); none in plain mode | point `MCP_JWKS_URI` at your IdP | same; add network policy |
| Ollama isolation | `internal` network shared with its proxy only | same, or bind Ollama to the proxy's host | NetworkPolicy: ingress to Ollama from the proxy pods only (or the proxy as a sidecar) |
| Egress | none at run time (outbound NAT off); downloads in `ollama-pull` | host firewall | egress NetworkPolicy; model pull as a Job |
| Limits | `mem_limit`, `cpus`, `pids_limit` per service | same | `resources.limits` / `requests` per container |

## GPU (a switch is built and tested on one machine)
**This tutorial runs on CPU.** It works on any laptop with Docker, with no GPU setup. On the
reference machine (16 cores) a 3B model generates about 26 tokens/s, which is fine for the demo.
A GPU is an option, not a requirement: it makes answers faster and makes bigger models practical.
It works only if **both the host and Docker are configured for it**. Nothing in this repo's
code changes; only how the Ollama container is started does.

**The switch.** `GPU=false` (the default) or `GPU=true`, in `.env` or on the command line:
```
make start GPU=true          # or: make up GPU=true / make mode MODE=plain GPU=true
```
`make start` and `make mode` write the value into `.env` (the `GPU=` line), so it survives a
mode switch and later `make up` runs keep it. It works the same in both security modes. The
switch sets `OLLAMA_RUNTIME` (`runc`, or `nvidia` for GPU), which `compose.yaml` passes to the
`ollama` service as `runtime:`; the Ollama image already sets `NVIDIA_VISIBLE_DEVICES=all`.
With `GPU=true`, `make up` first checks that Docker has an `nvidia` runtime and stops with
instructions if not. Why a runtime and not a device reservation
(`deploy.resources.reservations.devices`): a reservation naming the `nvidia` driver fails on a
machine without the toolkit even with `count: 0`, so it cannot be switched off (checked), while
`runtime: runc` is always valid.

**Tested (2026-10-22), RTX 5070 Ti 16 GB (Blackwell) in WSL2, Docker Engine 28.5, NVIDIA
Container Toolkit 1.20.1, Ollama 0.40.2:** `make start GPU=true` recreated Ollama with the
`nvidia` runtime; `ollama ps` shows both models `100% GPU` (about 5 GB of the 16 GB in use). The
hardened container works with the GPU unchanged: non-root, read-only root filesystem, `cap_drop:
[ALL]` (`CapEff` 0), `no-new-privileges`, and the 8 GB memory limit. Speed, single runs on the
same machine and model (`llama3.2:3b`): the first question after a start takes about 35 s (the
model is loaded onto the GPU once); after that a full agent answer takes 2 to 4 s, and the 8
evals finish in about 5 s in total (graph, 8/8), against about 47 s on the CPU (2 to 10 s per
question). Not measured: tokens per second, bigger models, or `make run-container`.

What a GPU setup needs (NVIDIA, Linux or WSL2; check the current Ollama and NVIDIA docs):
1. **Host:** a supported NVIDIA GPU and its driver. `nvidia-smi` must work on the host. On WSL2
   the driver is installed on Windows (with WSL support), not inside the Linux distro.
2. **Docker:** the NVIDIA Container Toolkit, with Docker configured to use it
   (`sudo nvidia-ctk runtime configure --runtime=docker`, then restart Docker). `docker info`
   must list an `nvidia` runtime. Check with
   `docker run --rm --gpus all <cuda-or-ubuntu-image> nvidia-smi`.

   **Where it goes on WSL2:** inside the WSL distro, next to the Docker Engine that runs there
   (`docker info` says Ubuntu, `dockerd` is a local service). Not on Windows: Windows needs only
   the NVIDIA driver. With Docker Desktop you would not install it yourself. Steps, from NVIDIA's
   install guide (check the current version of it): install `ca-certificates curl gnupg2`; add
   NVIDIA's apt repository and signing key (`signed-by`, stable channel); `apt-get update`;
   install `nvidia-container-toolkit`, `-base`, `libnvidia-container-tools` and
   `libnvidia-container1` at one pinned version; `nvidia-ctk runtime configure --runtime=docker`;
   `systemctl restart docker`. Before you start: back up `/etc/docker/daemon.json`, compare the
   key fingerprint with NVIDIA's published one, and take the newest release (the toolkit has had
   container-escape fixes in the past). It adds a root-trusted package source and a hook in
   container start-up; `apt-get remove nvidia-container-toolkit` and the `daemon.json` backup
   undo it. NVIDIA warns that with the systemd cgroup driver a container can lose GPU access
   after `systemctl daemon-reload`: recreate it (`make up`).
3. **Switch on:** `GPU=true`, as above.
4. **Verify:** after pulling a model and asking it one question, `ollama ps` inside the
   container should show the model running on the GPU, not 100% CPU.

Other cases:
- **AMD GPU:** needs Ollama's ROCm image and device mappings, a different setup.
- **Apple Silicon:** Docker cannot use the Mac GPU. Run Ollama natively on the Mac and set
  `LLM_BASE_URL` (its URL plus `/v1`) and `OLLAMA_BASE_URL` to it (see the next point for the
  containers).
- **Kubernetes:** needs a GPU node plus the NVIDIA device plugin, and a PVC for models.
- **Reuse a native Ollama** on any machine (already set up for its GPU) by pointing
  `LLM_BASE_URL` (plus `/v1`) and `OLLAMA_BASE_URL` at it. This is the simplest GPU path, since
  it skips Docker GPU setup. `.env` only covers what runs on the host. The `mcp-server` and
  `agent` containers set their own `LLM_BASE_URL` in the Compose files, and `mcp-server` embeds
  every search question, so point it at the same server
  ([course Part 13](../course/13-from-demo-to-real-work.md#step-133-what-changes)).

## Choices made because of tool limitations
- **Ollama runs from `src/ollama/Dockerfile`.** The upstream image stores models under
  `/root/.ollama`, which a non-root user cannot write. The Dockerfile adds a `/models` directory
  owned by uid 1000 and sets `OLLAMA_MODELS`.
- **Ollama host port is 11435**, because a native Ollama commonly owns 11434.
- **Caddy is rebuilt (`src/ollama/Dockerfile.proxy`).** The official binary has a file capability
  for binding ports below 1024; with `cap_drop: [ALL]` the kernel refuses to start it
  ("operation not permitted"). The Dockerfile copies the binary, which drops the attribute; we
  only use 8080/8443.
- **No internet via outbound NAT off, not `internal: true`.** A Compose network with
  `internal: true` also stops published ports from working (checked), so the default network
  sets `com.docker.network.bridge.enable_ip_masquerade: "false"` instead. On Kubernetes the same
  intent is an egress NetworkPolicy; the model download becomes a Job (or an init container) with
  its own, narrower policy. The exception is the `ollama` network between Ollama and its proxy:
  it is `internal: true`, which is fine there because Ollama publishes no port.
- **Models download in a one-off container** (`ollama-pull`), because connecting the running
  Ollama to a second network does not give it internet: its default route stays on the first
  network (checked).
- **Caddy sits in front of Ollama in both modes** (`ollama-proxy`). Ollama has no TLS or auth of
  its own, so it is never published; the proxy serves plain http in plain mode and https in
  secure mode (a second Caddyfile, `Caddyfile.tls`). Same container layout in both modes, so a
  mode switch changes the proxy's config, not the topology. HTTP/2 is off in both
  (`protocols h1`, because of a Critical bug in the Go version Caddy 2.11.x is built with).
  The proxy also does what Ollama cannot: an endpoint allowlist (both modes) and, in secure mode,
  an API key. Caddy reads the key with its `{file.*}` placeholder on each request, so the key
  stays a file like every other secret (Caddy has no `*_FILE` setting for a header value).
- **Qdrant snapshots dir is a world-writable tmpfs**, because a tmpfs is root-owned by default
  and the non-root qdrant user otherwise crashes at startup.
- **Qdrant healthcheck uses bash `/dev/tcp`**, because the image has no curl or wget.
- **Qdrant telemetry is disabled** (`QDRANT__TELEMETRY_DISABLED`). The OSS image sends anonymous
  usage stats by default. Remove the line in `compose.yaml` to opt in.
- **Embedding prefixes.** `nomic-embed-text` expects `search_document: ` and `search_query: `
  prefixes; `src/rag/__init__.py` adds them.
- **Tracing is off.** No LangSmith or LangChain tracing variables are set; do not add any.
