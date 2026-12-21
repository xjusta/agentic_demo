# The course: from zero to an AI agent, step by step

Fifteen short parts, numbered 00 to 14. Do them **in order**: each one builds on the one before.
Start at [Part 0](00-prerequisites.md). Every part ends with a link to the next one.

## How the docs are organized

| Where | What it is | When to open it |
|---|---|---|
| `docs/course/`, **numbered** | the path, one part per file | in order, from Part 0 |
| [`docs/deep-dives/`](../deep-dives/) | the details behind a part: design choices, security layers, test results | when a part says **Go deeper** |
| [`docs/reference/`](../reference/) | [commands](../reference/commands.md), [troubleshooting](../reference/troubleshooting.md), [glossary](../reference/glossary.md), [tech stack](../reference/tech-stack.md) | when you want to look something up |

**The rule:** numbered files are the path. Anything without a number is optional: open it when a
part links to it, or when you need to look something up.

## The parts

| Stage | Part | You learn | Time |
|---|---|---|---|
| **1. Get ready** | [0. Install the tools](00-prerequisites.md) | WSL2 (Windows), Docker, uv, make | 20 to 40 min |
| | [1. Set up](01-setup.md) | start the stack in plain mode, ask a first question | 30 min, mostly downloading |
| **2. The building blocks** | [2. A language model on its own](02-language-model.md) | what an LLM can and can't do; hallucination | 15 min |
| | [3. Tools](03-tools.md) | functions the model can ask for, and how it sees them | 15 min |
| | [4. RAG](04-rag.md) | embeddings, chunks, a vector database; add your own runbook | 25 min |
| | [5. MCP](05-mcp.md) | serving tools over the network | 15 min |
| **3. The agent** | [6. The agent loop](06-agent-loop.md) | the whole agent in about 40 lines of logic, no framework | 20 min |
| | [7. Evals](07-evals.md) | measuring an agent whose answers vary; break it on purpose | 20 min |
| | [8. LangGraph](08-langgraph.md) | the same agent as a graph; human approval; compare all three | 30 min |
| **4. Make it safe** | [9. Secure mode](09-secure-mode.md) | TLS, API keys, tokens from Keycloak, scopes | 25 min |
| | [10. Prompt injection](10-prompt-injection.md) | when a document attacks the model | 15 min |
| | [11. Tests and supply chain](11-tests-and-supply-chain.md) | tests, secret scans, SBOMs, CVE scans, pinned models | 20 min |
| **5. Beyond the laptop** | [12. GPU and other models](12-gpu-and-other-models.md) (optional) | a GPU switch; trying and pinning another model | 20 min |
| | [13. From this demo to real work](13-from-demo-to-real-work.md) | why Ollama and not vLLM; what each piece stands in for at work | 20 min |
| | [14. Stop, clean up, come back](14-stop-and-come-back.md) | pausing, resuming, cleaning up; what to build next | 5 min |

You can stop after any part. Stages 1 to 3 are the core, about 3 hours. Stage 4 adds about an
hour, and stage 5 another half hour.

## How every step works

- **Why**: what you are about to learn.
- **Do**: the exact commands. Copy them as they are.
- **You should see**: what a working result looks like.
- **What happened**: the idea behind it, in plain words.
- **Check yourself**: a question, with the answer folded underneath. Try answering before you
  open it.
- **At work**: how the step looks in a real team's setup.

**Commands** all run from the repository's root folder. A line starting with `#` is a comment,
not something to type. Every command, switch and default is in the
[reference](../reference/commands.md); the course only shows what each step needs.

## What you need

- **To know already:** how to use a terminal, basic Docker and Docker Compose (images,
  containers, volumes, `docker compose up`), enough Python to read a function, and the basics
  of CI/CD (pipelines, stages, deployments).
- **No knowledge of AI.** Every AI term is explained the first time it appears, and the
  [glossary](../reference/glossary.md) collects them all.
- **To run it:** Linux, or Windows with WSL2. [Part 0](00-prerequisites.md) installs everything.

## Lost?

- **Coming back after a break?** `make up`, then `make doctor`. It tells you whether everything
  is ready, and if not, what to run and which part explains it.
- **A step didn't work?** `make doctor` first, then
  [troubleshooting](../reference/troubleshooting.md).
- **A word you don't know?** The [glossary](../reference/glossary.md) says which part explains it.
- **A piece of software you don't know** (Grype, Caddy, uv, ...)? The [tech stack](../reference/tech-stack.md) says what it is and why it's here.
