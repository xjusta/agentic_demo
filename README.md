# agentic-ai-local

An incident-triage assistant built three ways to teach agentic AI to DevOps engineers, with
**LangGraph as the framework being taught**. Everything runs on one machine: no cloud account,
no credentials to request, nothing exposed beyond `127.0.0.1`.

It answers questions like *"deploy-web failed. Which stage, and how do I roll back?"* with two
tools: `get_pipeline_status` (mocked CI status) and `search_runbooks` (search over the team's
runbooks). The same agent is built three times: a hand-rolled loop, an explicit LangGraph graph
and a one-call prebuilt agent.

> **Start with [docs/walkthrough.md](docs/walkthrough.md).** This repo is a self-paced, hands-on course.
> It assumes **no knowledge of AI**: models, embeddings, RAG, tools, agents, MCP and LangGraph
> are all explained from scratch. It does assume basic Docker and Compose, enough Python to read
> a function, and everyday DevOps (CI pipelines, deployments). The walkthrough tells you what to
> run, in which order, with which switches, and what you should see after each step.

## Quick start

**Linux, or Windows with WSL2.** This is a Linux-based demo; macOS and plain Windows terminals
are not supported. You need Docker Engine with Compose, [uv](https://docs.astral.sh/uv/)
0.13.16 or newer, `make` and `git`, about 6 GB of disk and 8 GB of RAM. No GPU needed. Step by
step installation, WSL2 included:
[docs/reference.md, section 2](docs/reference.md#2-prerequisites-and-installing-the-tools).

```
make start MODE=plain                  # first run: 10 to 30 minutes, mostly downloads
make run Q="Why did build-api fail?"   # ask the agent a question
make down                              # stop; models and data are kept
```

## The three agents

Pick one with `AGENT=`; everything else stays the same.

| `AGENT=` | Built as | Ask a question | Run the evals |
|---|---|---|---|
| `loop` (default) | a plain loop, no framework | `make run Q="..."` | `make eval` |
| `graph` | an explicit LangGraph graph | `make run AGENT=graph Q="..."` | `make eval AGENT=graph` |
| `prebuilt` | one `create_agent(...)` call | `make run AGENT=prebuilt Q="..."` | `make eval AGENT=prebuilt` |

`make run-container` runs any of them in a container instead, and `make run AGENT=graph
APPROVE=true` asks you before each tool call. Details:
[docs/reference.md, section 5](docs/reference.md#5-run-the-agents).

## Documentation

| Doc | What it is for |
|---|---|
| [docs/walkthrough.md](docs/walkthrough.md) | **Start here.** The learning path: every step in order, with exercises |
| [docs/reference.md](docs/reference.md) | Look things up: every command and switch, configuration, troubleshooting |
| [docs/00-agents.md](docs/00-agents.md) | The three agents (loop, graph, prebuilt), the MCP tool server, and what tuning taught us |
| [docs/01-security.md](docs/01-security.md) | The two modes, each security layer, Keycloak, secrets, scanning, what is not covered |
| [docs/02-current-flow.md](docs/02-current-flow.md) | Who talks to whom, with which credential: sequence diagrams per mode |
| [docs/03-portability.md](docs/03-portability.md) | What changes on a remote host or Kubernetes, and GPU notes |
| [docs/04-production-next-steps.md](docs/04-production-next-steps.md) | What production would still need |

## Privacy

Published ports bind to `127.0.0.1`. Qdrant's anonymous telemetry is disabled. No LangChain or
LangSmith tracing is configured. Setup downloads images and models; normal use sends nothing out.

## License

MIT, see [LICENSE](LICENSE).
