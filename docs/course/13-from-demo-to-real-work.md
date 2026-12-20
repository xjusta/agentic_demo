# Part 13: From this demo to real work

> **Part 13 of 14** · Stage 5: Beyond the laptop · About 20 min of reading · Before this: [Part 12](12-gpu-and-other-models.md) · [All parts](README.md)

**Why:** you built an agent on your laptop. At work it runs against other servers, with other
logins and much more data. This part shows which of the pieces you learned stay the same,
which change, and what each piece in this repo stands in for. Most of it is reading; one
step lets you see the portable API with your own eyes.

## Step 13.1: Why this course uses Ollama, not vLLM

> **Disclaimer.** This course uses **Ollama** because it is the one model server that runs on
> everyone's machine: on a CPU alone, or on NVIDIA or AMD GPUs, or on Apple Silicon. It
> needs no special hardware, it is one container, and it downloads compressed (quantized)
> models small enough for a laptop with 8 GB of RAM. (The course itself still needs Linux or
> WSL2, see [Part 0](00-prerequisites.md).)
>
> It is **not** what most teams use to serve models to many users. That job usually goes to
> **vLLM** (or a similar server such as Hugging Face TGI or NVIDIA's own), or to a **hosted
> API**. vLLM is built for GPU servers, NVIDIA's above all: it expects a GPU with enough memory
> for the whole model. On our laptops, it would have shut most of the team out of the course.

The three ways to get a model, side by side:

| | Ollama (this course) | vLLM (self-hosted, production) | Hosted API (Azure OpenAI, Bedrock, Vertex AI, Anthropic, OpenAI, ...) |
|---|---|---|---|
| Runs on | any laptop or server; CPU, NVIDIA, AMD, Apple | GPU servers, mainly NVIDIA | the provider's servers |
| Built for | one person, easy setup | many users at once, high throughput | not running anything yourself |
| Models | compressed (GGUF) models from Ollama's library | full-size models from Hugging Face | the provider's models |
| API | its own (`/api/chat`), plus an OpenAI-compatible `/v1` | OpenAI-compatible `/v1` | each provider's own, often OpenAI-compatible too |
| Your data | stays on your machine | stays in your network | goes to the provider, under your contract |
| You pay for | your hardware | GPU servers | every token |

## Step 13.2: What stays exactly the same

These are what the course was really about, and they don't depend on the model server:

- **The message format.** A list of messages in (system, user, assistant, tool), one message
  out. A tool call is a name plus JSON arguments. Every server and API above works this way.
- **Tools.** Name, description, parameters: written for the model, validated by you
  ([Part 3](03-tools.md)).
- **The agent loop** ([Part 6](06-agent-loop.md)) and the frameworks around it
  ([Part 8](08-langgraph.md)).
- **RAG and MCP** ([Part 4](04-rag.md), [Part 5](05-mcp.md)).
- **Evals** ([Part 7](07-evals.md)). They matter *more* when you switch models: tool calling is
  the part that differs most between models.
- **Every security layer** ([Parts 9 to 11](09-secure-mode.md)): least-privilege tools,
  short-lived tokens, untrusted text, pinned dependencies.

## Step 13.3: What changes

- **The address and the login: configuration, no code.** Every part of this repo that talks to
  the model (the three agents and RAG) does it in one module, `src/llm.py`, over the
  OpenAI-compatible API, the same API vLLM and most hosted models serve. Moving means new
  values for `LLM_BASE_URL` (the URL, ending in `/v1`), `LLM_API_KEY_FILE` (a file with the
  key) and the model names. No agent code changes.
- **In two places, which must agree.** `.env` holds the settings for what runs on your machine
  (`make run`, `make eval`, `make ingest`). The containers get theirs from the Compose files: the
  `mcp-server` and `agent` services set their own `LLM_BASE_URL`, because inside Docker the proxy
  has another address (`ollama-proxy:8080`, not `127.0.0.1:11435`). That matters most for the
  runbook search. `make ingest` embeds the runbooks on your machine, while `search_runbooks`
  embeds each question inside `mcp-server`. Both must use the same embedding model, or the
  search finds nonsense. At work this is the classic "works on my machine": one setting, two
  environments. A test (`tests/test_compose.py`) checks that the containers use the local
  proxy, so update it in the same change.
- **The Ollama-only jobs stay behind.** Pulling a model and pinning its digest
  (`make pull-models`, `models.lock`) has no OpenAI-compatible equivalent, so those use
  Ollama's own API. Against vLLM or a hosted API, the platform team decides which model runs,
  and those jobs don't apply. `make doctor` notices when the model API is elsewhere and skips
  its Ollama check.
- **The model.** Usually bigger and better at tool calling than `llama3.2:3b`. Re-run the evals:
  some failures go away, and new ones appear.
- **The embeddings.** If the embedding model changes, run ingest again. Vectors from different
  models are not comparable, like hashes from different hash functions.
- **Limits and costs.** Rate limits, latency, a price per token, and what data you're allowed
  to send outside the company.

## Step 13.4: What each piece of this repo stands in for

| In this repo | At work, usually |
|---|---|
| Ollama + `llama3.2:3b` | vLLM on GPU nodes, or a hosted API through a company gateway |
| `ollama-proxy` (key, allowlist, size limit) | an AI gateway or API gateway: auth, quotas, logging, model allowlist |
| Qdrant with 5 runbooks | pgvector, OpenSearch, a managed search service, or a Qdrant cluster, fed from Confluence, Git or tickets |
| `mcp-server` with 2 mocked tools | internal MCP servers in front of real systems, plus vendor ones (GitHub, GitLab, Atlassian, Kubernetes) |
| Keycloak | the company identity provider (Entra ID, Okta) |
| `secrets/` from `make secrets` | Vault or the cloud's secret manager, and the company PKI |
| Docker Compose on one machine | Kubernetes ([portability](../deep-dives/portability.md)) |
| `make eval` by hand | an eval job in CI that blocks a bad prompt or model change |
| `models.lock` | an internal model registry or mirror |
| `APPROVE=true` | approval steps in chat or ticketing tools for any tool that changes something |

## Step 13.5: See the portable API

**Do:** this is the kind of request every agent in this repo sends (they add the tool list),
without any of the repo's code. In
plain mode:
```
curl -s http://127.0.0.1:11435/v1/chat/completions -d '{
  "model": "llama3.2:3b",
  "messages": [{"role": "user", "content": "In one sentence: what is vLLM?"}]
}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"])'
```
In secure mode, add `--cacert secrets/ca.crt -H "Authorization: Bearer $(cat secrets/ollama_api_key)"`
and use `https://`.

**You should see:** a one-sentence answer. Quite possibly a wrong one: when we tried it, the 3B
model confidently explained that vLLM is a "Vision Language Model". That's the hallucination
from [Part 2](02-language-model.md), and a reminder of why the agent fetches facts with tools.

**What happened:** that's the OpenAI-compatible format: `messages` in, `choices[0].message`
out. Point the same `curl` at a vLLM server or a hosted API, with its URL and key, and it works
unchanged. That's why moving the agents is configuration.

## Check yourself

The platform team gives you a vLLM endpoint with the OpenAI-compatible API, a URL and a key.
What do you change in this repo to use it, and what do you run afterwards?

<details><summary>Answer</summary>

1. In `.env`: `LLM_BASE_URL` to the endpoint's URL (ending in `/v1`), `LLM_API_KEY_FILE` to a
   file holding the key, and `CHAT_MODEL` and `EMBED_MODEL` to the names the endpoint serves.
2. The same URL and key for the `mcp-server` and `agent` services in the Compose files. Above
   all for `mcp-server`: it embeds every search question, so it must use the same embedding
   model as `make ingest`. Update `tests/test_compose.py`, which checks the old address.
3. No agent code. The agents and RAG already talk the OpenAI-compatible API through
   `src/llm.py`; the tools, the prompt, the graph and MCP stay the same.
4. The `ollama-proxy` allowlist and the model pin check no longer apply: the platform's
   gateway and model registry do those jobs now.
5. If the embeddings move too, run `make ingest` again: the old vectors don't fit a new model.
6. Run `make eval` for every agent, several times, and compare with your scores from
   [Part 8](08-langgraph.md).
</details>

---

**Next:** [Part 14: Stop, clean up, come back](14-stop-and-come-back.md) → · ← [Part 12](12-gpu-and-other-models.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [what production would still need](../deep-dives/production-gaps.md).
