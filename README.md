# agentic-demo

A hands-on course in agentic AI for DevOps engineers. You build an incident-triage assistant
that answers questions like *"deploy-web failed. Which stage, and how do I roll back?"*, and you
build it three ways: a hand-written loop, a LangGraph graph and a one-call prebuilt agent.
Everything runs on your own machine: no cloud account, no credentials to request, nothing
exposed beyond `127.0.0.1`.

**You need no knowledge of AI.** Models, embeddings, RAG, tools, agents, MCP and LangGraph are
all explained from scratch. You do need basic Docker and Compose, enough Python to read a
function, and everyday DevOps (CI pipelines, deployments).

> **A quick start, kept small on purpose.** This is a lightweight, fast-track demo: each part
> shows one idea with the least code and setup that makes it work, so nothing gets in the way
> while you learn. It is not a production setup: what a real one adds is in
> [production gaps](docs/deep-dives/production-gaps.md).
> The details are in the optional [deep dives](docs/deep-dives/),
> and more is coming: see the [roadmap](ROADMAP.md).

## ▶ Start here: [Part 0, Install the tools](docs/course/00-prerequisites.md)

Then follow the **Next →** link at the bottom of each part. That's the whole path.

## The journey

Five stages, left to right. Follow the parts in order:

```mermaid
flowchart LR
    subgraph S1["1. Get ready"]
        direction TB
        P00["00 Install tools"] --> P01["01 Set up"]
    end
    subgraph S2["2. The building blocks"]
        direction TB
        P02["02 A language model"] --> P03["03 Tools"] --> P04["04 RAG"] --> P05["05 MCP"]
    end
    subgraph S3["3. The agent"]
        direction TB
        P06["06 The agent loop"] --> P07["07 Evals"] --> P08["08 LangGraph"]
    end
    subgraph S4["4. Make it safe"]
        direction TB
        P09["09 Secure mode"] --> P10["10 Prompt injection"] --> P11["11 Tests, supply chain"]
    end
    subgraph S5["5. Beyond the laptop"]
        direction TB
        P12["12 GPU, other models<br/>(optional)"] --> P13["13 From this demo<br/>to real work"] --> P14["14 Stop and<br/>come back"]
    end
    S1 --> S2 --> S3 --> S4 --> S5
    classDef optional stroke-dasharray: 5 5
    class P12 optional
```

About 30 minutes of setup (mostly downloading), then 15 to 30 minutes per part. You can stop
after any part. The list of parts, with what each one teaches:
[docs/course/README.md](docs/course/README.md).

## Lost?

| If you are... | Do this |
|---|---|
| coming back after a break | `make up`, then `make doctor`: it checks everything and tells you the next fix |
| wanting to start over from scratch | `make reset` (asks first), then [Part 1](docs/course/01-setup.md) |
| stuck on a step | `make doctor`, then [troubleshooting](docs/reference/troubleshooting.md) |
| looking for a command or a switch | [reference](docs/reference/commands.md) |
| meeting a word you don't know | [glossary](docs/reference/glossary.md) |
| wondering what a piece of software is and why it's here (Grype, Caddy, uv, ...) | [tech stack](docs/reference/tech-stack.md) |

## How the docs are organized

**Numbered files are the path; everything else is optional, for when a part sends you there.**

| Folder | What is in it |
|---|---|
| [`docs/course/`](docs/course/README.md) | **the path**: parts 00 to 14, in order |
| [`docs/deep-dives/`](docs/deep-dives/README.md) | the details behind the parts: agents, security, request flows, portability, production gaps |
| [`docs/reference/`](docs/reference/commands.md) | look things up: commands and switches, troubleshooting, glossary, tech stack |
| [`ROADMAP.md`](ROADMAP.md) | what this repo will build next, and why |
| [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md) | how to propose a change; how to report a vulnerability privately |

## Why Ollama, and not vLLM?

> The models run on **Ollama** because it works on everyone's machine: on a CPU alone, or on
> NVIDIA or AMD GPUs, or on Apple Silicon, with models small enough for 8 GB of RAM. Most teams
> serve models in production with **vLLM**, or use a hosted API. vLLM is built for GPU
> servers, mainly NVIDIA, which most of our laptops aren't. What you learn here carries over
> unchanged: the message format, tools, the agent loop, RAG, MCP, evals and the security
> layers. The agents even use the same OpenAI-compatible API that vLLM serves, so switching
> is configuration: a URL, a key and the model names.
> [Part 13](docs/course/13-from-demo-to-real-work.md) explains it in detail.

## What you need

Linux, or Windows with WSL2 (macOS and plain Windows terminals are not supported). Docker
Engine with Compose, [uv](https://docs.astral.sh/uv/) 0.13.16 or newer, `make` and `git`,
about 6 GB of disk and 8 GB of RAM. No GPU needed. [Part 0](docs/course/00-prerequisites.md)
installs it all, step by step.

<details><summary>Already done the course? The three commands you'll use most</summary>

```
make start MODE=plain                  # first run: 10 to 30 minutes, mostly downloads
make run Q="Why did build-api fail?"   # ask the agent; AGENT=loop|graph|prebuilt picks one
make down                              # stop; models and data are kept
```
Everything else: [reference](docs/reference/commands.md).
</details>

## Coming next

The next round is a real pipeline. Details and status: [ROADMAP.md](ROADMAP.md).

- **Evals in CI:** a prompt change that makes the agent's answers worse fails the pull request.
- **Scan reports kept:** each CI run's SBOMs and scan results are saved, not thrown away.
- **CI as a required check:** a failing run blocks the merge.
- **Signed images on GitHub's registry:** build, scan, sign and publish once; everyone runs that
  same image.

## Privacy

Published ports bind to `127.0.0.1`. Qdrant's anonymous telemetry is disabled. No LangChain or
LangSmith tracing is configured. Setup downloads images and models; normal use sends nothing out.

## License

MIT, see [LICENSE](LICENSE).

## Architecture

Every piece, on the host and in Docker, and what talks to what, in which order, with which
credential. Message by message, for both modes: [request flows](docs/deep-dives/request-flows.md).

### Structure and request path (secure mode)

```mermaid
flowchart TB
    %% ---------- host ----------
    subgraph HOST["Host: Linux or WSL2 · every published port on 127.0.0.1"]
        direction LR
        YOU(["You: make start · make run · make eval"])
        AGENT["Agent, native<br/>loop | graph | prebuilt<br/>src/agent · settings from .env"]
        INGEST["make ingest<br/>data/corpus/*.md → chunk → injection check"]
        SECRETS[("secrets/ · gitignored<br/>dev CA + per-service certs<br/>API keys · client secret<br/>made by make secrets")]
        YOU --> AGENT
        YOU --> INGEST
    end

    %% ---------- compose ----------
    subgraph COMPOSE["Docker Compose project agentic-demo · every container non-root, read-only, no capabilities"]
        subgraph NET_DEFAULT["network default · outbound NAT off: no internet"]
            direction LR
            KC["keycloak :8443<br/>OAuth 2.0 authorization server<br/>realm incident-triage · client triage-agent<br/>scopes pipelines:read, runbooks:read"]
            MCP["mcp-server :8000 · FastMCP<br/>OAuth resource server<br/>checks JWT: signature · issuer · audience · expiry · scope<br/>tools: get_pipeline_status (mock), search_runbooks"]
            PROXY["ollama-proxy :11435 · Caddy<br/>TLS · API key · endpoint allowlist · 2 MB limit"]
            QDRANT["vector-db :6333 · Qdrant<br/>TLS · API key"]
            AGENTC["agent container<br/>profile agent · make run-container<br/>same code, service names instead of 127.0.0.1"]
        end
        subgraph NET_OLLAMA["network ollama · internal: only the proxy gets in"]
            OLLAMA["ollama :11434, not published<br/>llama3.2:3b (chat) · nomic-embed-text (embeddings)"]
        end
        subgraph NET_DL["network downloads · the only one with internet"]
            PULL["ollama-pull<br/>one-off: make pull-models<br/>then digests checked against models.lock"]
        end
        VMODELS[("volume ollama-models")]
        VQDRANT[("volume qdrant-data")]
    end

    NET(("Internet<br/>ollama.com"))

    %% ---------- app layer: one question, in order ----------
    AGENT -- "1 · token request: client ID + secret<br/>OAuth 2.0 client credentials · https" --> KC
    KC -. "2 · access token: JWT, 5 min<br/>aud incident-triage-mcp · scopes" .-> AGENT
    AGENT -- "3 · question + tool list<br/>POST /v1/chat/completions · Bearer API key" --> PROXY
    AGENT -- "4 · tool call over MCP · Bearer JWT" --> MCP
    MCP -- "5 · public keys (JWKS)<br/>first call only, then cached" --> KC
    MCP -- "6 · search_runbooks: embed the query<br/>POST /v1/embeddings · API key" --> PROXY
    MCP -- "7 · vector search · api-key header" --> QDRANT
    PROXY -- "allowed calls only · plain http, inside" --> OLLAMA
    AGENTC -. "same as 1, 3, 4, by service name" .-> MCP

    %% ---------- data loading ----------
    INGEST -- "embed chunks · API key" --> PROXY
    INGEST -- "upsert vectors · api-key" --> QDRANT

    %% ---------- infra layer ----------
    PULL -- "download models" --> NET
    PULL -- "writes" --> VMODELS
    VMODELS -. "read-only" .-> OLLAMA
    QDRANT --- VQDRANT
    SECRETS -. "mounted read-only at /run/secrets<br/>(ca.key never leaves the host)" .-> COMPOSE
    SECRETS -. "paths in .env" .-> AGENT

    classDef host fill:#eef6ff,stroke:#4a7ab8
    classDef auth fill:#fff4e0,stroke:#c98a1b
    classDef data fill:#eefaf0,stroke:#3c9a52
    classDef optional stroke-dasharray: 5 5
    class YOU,AGENT,INGEST,SECRETS host
    class KC,MCP auth
    class VMODELS,VQDRANT,QDRANT data
    class AGENTC,PULL optional
```

Plain mode (`make start MODE=plain`): no keycloak, no TLS, no API keys, no JWT; arrows 1, 2 and 5
disappear, the proxy keeps only its endpoint allowlist and size limit.

### Lifetime: what happens when

```mermaid
flowchart LR
    S1["make secrets<br/>CA, certs, keys<br/>(renew under 30 days left)"]
    S2["make up · start order by health checks<br/>ollama → ollama-proxy<br/>vector-db · keycloak (realm imported)<br/>→ mcp-server"]
    S3["make pull-models<br/>ollama-pull downloads<br/>digests vs models.lock"]
    S4["make ingest<br/>runbooks → vectors in Qdrant"]
    S5["make run<br/>first call: token + JWKS fetched<br/>token renewed after 80% (4 of 5 min)"]
    S6["later<br/>make secrets / secrets-rotate<br/>→ containers recreated on next make up"]
    S1 --> S2 --> S3 --> S4 --> S5 -.-> S6
```
