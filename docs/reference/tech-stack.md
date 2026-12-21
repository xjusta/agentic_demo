# Tech stack: every piece of software in this repo

What each piece of software is, what it does here, and where you meet it. Optional reading: the
course explains each one when you need it. Not the agent's tools: those are the MCP tools
(`search_runbooks`, `get_pipeline_status`) in [Part 5](../course/05-mcp.md).

Versions are the pinned ones. Where they are pinned: `uv.lock` (Python libraries),
`.python-version`, the `FROM` lines in `src/*/Dockerfile*` and the images in `compose.yaml`
(container images, by digest), the top of the `Makefile` (scanners and linters),
`.pre-commit-config.yaml` and `models.lock` (models). "At work" names what you may meet instead.

Also in this folder: [commands](commands.md), [troubleshooting](troubleshooting.md),
[glossary](glossary.md) (AI terms).

## Contents

- [AI and agents](#ai-and-agents)
- [Data and serving](#data-and-serving)
- [Security and identity](#security-and-identity)
- [Build and run](#build-and-run)
- [Checks and supply chain](#checks-and-supply-chain)

## AI and agents

| Software | What it is | What it does here | Where | At work |
|---|---|---|---|---|
| **Ollama** 0.40.2 | a server that runs language models on your own machine, with or without a GPU | runs the chat and embedding models; answers the OpenAI-compatible API (`/v1`) | `ollama` service, `src/ollama/Dockerfile`; [Part 2](../course/02-language-model.md) | vLLM on NVIDIA GPUs, or a hosted API ([Part 13](../course/13-from-demo-to-real-work.md)) |
| **llama3.2:3b** | a small chat model (3 billion weights) from Meta | answers questions and asks for tool calls | `CHAT_MODEL` in `.env`, `models.lock`; [Part 2](../course/02-language-model.md) | bigger models; [Part 12](../course/12-gpu-and-other-models.md) tries one |
| **nomic-embed-text** | an embedding model: turns text into 768 numbers | makes the runbook chunks and the search queries searchable by meaning | `EMBED_MODEL` in `.env`, `models.lock`; [Part 4](../course/04-rag.md) | any embedding model, hosted or local |
| **openai** (Python) 3.74.1 | the client library for the OpenAI-compatible API | the hand-written agent, the embeddings and `make doctor` talk to the model with it | `src/llm.py`; [Part 6](../course/06-agent-loop.md) | the same library works for vLLM, Ollama and most hosted APIs |
| **ollama** (Python) 0.6.3 | the client for Ollama's own API | only for Ollama-specific jobs: the model pin check and `make doctor` | `scripts/check_models.py`; [Part 1](../course/01-setup.md) | not needed with another model server |
| **LangChain** 1.4.4, **langchain-openai** 1.8.11 | building blocks for LLM applications: model clients, messages, tools | the model client of the LangGraph agents; `create_agent` builds the prebuilt agent; `langchain.mcp` turns MCP tools into LangChain tools | `src/agent/graph.py`, `src/agent/prebuilt.py`; [Part 8](../course/08-langgraph.md) | LlamaIndex, or the providers' own SDKs |
| **LangGraph** 1.2.14 | a framework that builds agents as graphs of steps, with pause and resume | the `graph` agent, including the human-approval pause | `src/agent/graph.py`; [Part 8](../course/08-langgraph.md) | other agent frameworks (CrewAI, AutoGen, the OpenAI Agents SDK), or your own loop like `src/agent/loop.py` |
| **FastMCP** 4.1.0 | a Python framework for MCP servers and clients | serves the two tools over MCP, checks the Keycloak token in secure mode | `src/mcp_server/server.py`; [Part 5](../course/05-mcp.md) | the official MCP SDKs, or any MCP server your company already runs |

## Data and serving

| Software | What it is | What it does here | Where | At work |
|---|---|---|---|---|
| **Qdrant** 1.19.2, **qdrant-client** 1.19.1 | a vector database: stores embeddings and finds the closest ones | holds the runbook chunks that `search_runbooks` searches | `vector-db` service, `src/rag/`; [Part 4](../course/04-rag.md) | pgvector (inside PostgreSQL), Weaviate, Milvus, Elasticsearch, a managed vector store |
| **Caddy** 2.11.9 | a web server and reverse proxy | the only way in to Ollama: allows a short list of endpoints, checks the API key and serves TLS in secure mode | `ollama-proxy` service, `src/ollama/Caddyfile*`; [Part 2](../course/02-language-model.md), [Part 9](../course/09-secure-mode.md) | nginx, Envoy, an API gateway, an LLM gateway such as LiteLLM |

## Security and identity

| Software | What it is | What it does here | Where | At work |
|---|---|---|---|---|
| **Keycloak** 26.8.3 | an open-source identity provider: issues tokens to users and services | gives each agent a short-lived token (a JWT) with one scope per tool | `keycloak` service, `src/keycloak/`; [Part 9](../course/09-secure-mode.md) | your company's identity provider (Entra ID, Okta, Auth0, Keycloak) |
| **cryptography** (Python) | a library for keys and certificates | `make secrets` creates a local certificate authority, the TLS certificates and the keys | `scripts/dev_secrets.py`; [Part 9](../course/09-secure-mode.md) | certificates from your company's CA or cert-manager; secrets in Vault or a cloud secret manager |

## Build and run

| Software | What it is | What it does here | Where | At work |
|---|---|---|---|---|
| **Docker Engine** and **Docker Compose** | containers, and a file that starts several of them together | runs every service, on a network with no internet access | `compose.yaml`, `compose.secure.yaml`; [Part 0](../course/00-prerequisites.md), [Part 1](../course/01-setup.md) | Kubernetes, Podman |
| **uv** 0.13.16 | a fast Python package and project manager | installs Python 3.14.11 and the exact libraries in `uv.lock`, locally and in the images | `pyproject.toml`, `uv.lock`; [Part 0](../course/00-prerequisites.md), [Part 1](../course/01-setup.md) | pip with a requirements file, Poetry |
| **Python** 3.14.11 | the language of the agents, the MCP server and the scripts | | `.python-version` | |
| **Make** | runs named commands from a `Makefile` | every step is a `make` target, so the course and CI run the same commands | `Makefile`; [commands](commands.md#every-make-target) | just, Taskfile, plain scripts |
| **WSL2** (Windows only) | Linux inside Windows | runs the whole stack on a Windows machine | [Part 0](../course/00-prerequisites.md#step-01-windows-only-wsl2) | |
| **NVIDIA Container Toolkit** (optional) | lets containers use an NVIDIA GPU | `GPU=true` gives Ollama the GPU | [Part 12](../course/12-gpu-and-other-models.md) | the same on GPU servers |

## Checks and supply chain

| Software | What it is | What it does here | Where | At work |
|---|---|---|---|---|
| **pytest** 9.1.1 | the usual Python test runner | 78 unit tests: the agent loop, tools, RAG, MCP, security, Keycloak, secrets, Compose policy, model client | `tests/`; [Part 11](../course/11-tests-and-supply-chain.md) | the same |
| **pre-commit** 4.7.0 | a tool that runs checks before each `git commit`, listed in `.pre-commit-config.yaml` | runs gitleaks and ruff on what you are about to commit | `.pre-commit-config.yaml`, `make hooks`; [Part 11](../course/11-tests-and-supply-chain.md) | the same file in most repos, often with linters and formatters too |
| **ruff** 0.17.8 | a fast Python linter and formatter | checks and formats every Python file (100 columns); in the commit hook, `make lint` and CI | `pyproject.toml` (`[tool.ruff]`), `make lint`; [Part 11](../course/11-tests-and-supply-chain.md) | the same, or flake8, isort and black, which it replaces |
| **gitleaks** 8.30.1 | a secret scanner: finds keys, tokens and passwords in git | blocks a commit that adds a secret; `make secret-scan` checks the whole history | `make secret-scan`, `.pre-commit-config.yaml`; [Part 11](../course/11-tests-and-supply-chain.md) | GitHub secret scanning, TruffleHog |
| **hadolint** 2.15.1 | a linter for Dockerfiles | flags risky or sloppy Dockerfile lines | `make check-config`; [Part 11](../course/11-tests-and-supply-chain.md) | the same, or Checkov |
| **Syft** 1.52.0 | lists everything inside an image: an SBOM (software bill of materials) | writes one SBOM per image to `reports/` | `make sbom`; [Part 11](../course/11-tests-and-supply-chain.md) | the same, or Trivy, or your registry's built-in scanning |
| **Grype** 0.119.0 | a vulnerability scanner: checks an SBOM against known CVEs | fails on Critical findings; accepted ones, each with a reason, are in `.grype.yaml` | `make scan`; [Part 11](../course/11-tests-and-supply-chain.md), [security, section 5](../deep-dives/security.md#5-supply-chain-sboms-cve-scan-and-accepted-findings) | Trivy, Snyk, Dependabot, your registry's scanner |
| **GitHub Actions** | GitHub's CI service | runs the tests, checks and scans on every pull request; the image scan only when an image input changed | `.github/workflows/ci.yml`; [Part 11](../course/11-tests-and-supply-chain.md) | GitLab CI, Jenkins, Azure Pipelines |

Why Syft and Grype rather than Trivy, the most common choice: Trivy's release pipeline was
compromised in March 2026 ([security](../deep-dives/security.md), section 5).
