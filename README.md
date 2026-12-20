# agentic-ai-local

A hands-on course in agentic AI for DevOps engineers. You build an incident-triage assistant
that answers questions like *"deploy-web failed. Which stage, and how do I roll back?"*, and you
build it three ways: a hand-written loop, a LangGraph graph and a one-call prebuilt agent.
Everything runs on your own machine: no cloud account, no credentials to request, nothing
exposed beyond `127.0.0.1`.

**You need no knowledge of AI.** Models, embeddings, RAG, tools, agents, MCP and LangGraph are
all explained from scratch. You do need basic Docker and Compose, enough Python to read a
function, and everyday DevOps (CI pipelines, deployments).

## ▶ Start here: [Part 0, Install the tools](docs/course/00-prerequisites.md)

Then follow the **Next →** link at the bottom of each part. That's the whole path.

## The journey

```
 1. Get ready          2. The building blocks          3. The agent            4. Make it safe              5. Beyond the laptop
 ─────────────         ──────────────────────          ────────────            ───────────────              ────────────────────
 00 Install tools  ──► 02 A language model      ──►    06 The agent loop  ──►  09 Secure mode          ──►  12 GPU, other models (optional)
 01 Set up             03 Tools                        07 Evals                10 Prompt injection          13 From this demo to real work
                       04 RAG                          08 LangGraph            11 Tests, supply chain       14 Stop and come back
                       05 MCP
```

About 30 minutes of setup (mostly downloading), then 15 to 30 minutes per part. You can stop
after any part. The list of parts, with what each one teaches:
[docs/course/README.md](docs/course/README.md).

## Lost?

| If you are... | Do this |
|---|---|
| coming back after a break | `make up`, then `make doctor`: it checks everything and tells you the next fix |
| stuck on a step | `make doctor`, then [troubleshooting](docs/reference/troubleshooting.md) |
| looking for a command or a switch | [reference](docs/reference/commands.md) |
| meeting a word you don't know | [glossary](docs/reference/glossary.md) |

## How the docs are organized

**Numbered files are the path; everything else is optional, for when a part sends you there.**

| Folder | What is in it |
|---|---|
| [`docs/course/`](docs/course/README.md) | **the path**: parts 00 to 14, in order |
| [`docs/deep-dives/`](docs/deep-dives/README.md) | the details behind the parts: agents, security, request flows, portability, production gaps |
| [`docs/reference/`](docs/reference/commands.md) | look things up: commands and switches, troubleshooting, glossary |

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

## Privacy

Published ports bind to `127.0.0.1`. Qdrant's anonymous telemetry is disabled. No LangChain or
LangSmith tracing is configured. Setup downloads images and models; normal use sends nothing out.

## License

MIT, see [LICENSE](LICENSE).
