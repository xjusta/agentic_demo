# The agents: loop, graph and prebuilt

> **Deep dive**, optional. Best read after [Part 8](../course/08-langgraph.md). [Back to the course](../course/README.md)

This repo builds one agent three times, from least to most abstraction. All three use the same
tools, system prompt, iteration limit and evals, so any difference between them comes from how
they are built, not from what they know. How to run each one: [reference, "Run the agents"](../reference/commands.md#run-the-agents).

| File | Name means | What you learn from it |
|---|---|---|
| `src/agent/loop.py` | the agent is a loop | an agent is a `for` loop around a model, nothing more (no framework) |
| `src/agent/graph.py` | the agent is a graph | the same loop drawn as nodes and edges, the LangGraph way (**the main lesson**) |
| `src/agent/prebuilt.py` | the agent comes pre-assembled | the same agent built for you by one call, `langchain.agents.create_agent` |

Read them in that order: write it by hand, then build it explicitly, then use the shortcut once
you know what is inside it.

## 1. What an agent is

An agent is a loop around a language model. Nothing more.

```
question ──► model ──► did it ask for a tool? ──no──► final answer
               ▲                  │ yes
               │                  ▼
               └──── tool result ◄── run the tool
```

The model never runs anything itself. It only answers with text, or with a request: "call this
tool with these arguments". The code around it runs the tool and hands the result back.

## 2. Where the tools live: the MCP server

MCP (Model Context Protocol) is a standard way for an agent to discover and call tools that live
in another process, maybe on another machine. Think of it as an API for tools, where the caller
is a model.

```
agent ──(MCP over HTTP, MCP_SERVER_URL)──► mcp-server ──► src/tools/ ──► Qdrant / Ollama
```

- `src/tools/`: plain Python functions. No MCP, no LLM.
  - `get_pipeline_status(pipeline)`: mocked CI status (pipeline, status, last run, failed stage).
  - `search_runbooks(query, top_k=3)`: RAG over the markdown runbooks in `data/corpus/`.
- `src/mcp_server/server.py`: registers those functions as tools with `fastmcp`. The type hints
  become the JSON schema; the docstring becomes the description the model reads.
- The agents only know the URL. They call `list_tools` to discover what exists.

**Transport.** Streamable HTTP at `/mcp`, so the server can run on a different machine from the
agent. Locally it listens on `127.0.0.1:8000`. Stdio (a subprocess) also exists in MCP but is
not used here, because it ties the tool server to the agent's machine.

**Health and auth.** `GET /healthz` returns `ok`, for Compose and Kubernetes readiness checks;
it needs no token. Everything else needs a JWT from Keycloak in secure mode (the default), and
each tool needs its own scope. The single place for this is `auth_from_env()` in `server.py`.
Details: [security.md](security.md).

**Why the tool docstrings matter.** The model decides which tool to call from the tool's name
and description only. Vague descriptions give wrong tool choices. This is the most common cause
of a "bad" agent.

## 3. `loop.py`: the agent by hand

About 40 lines of logic, no framework. The only libraries are the OpenAI client (talk to the
model over the OpenAI-compatible API, `src/llm.py`) and the MCP client (talk to the tool
server). Read `run_agent` top to bottom:

1. **List the tools** from the MCP server and describe them to the model as JSON schemas. The
   model never sees our Python code, only each tool's name, description and parameters.
2. **Call the model** with the whole conversation so far plus the tool list.
3. **No tool call in the reply?** Then `content` is the final answer. Return it.
4. **Tool call?** Run each requested tool over MCP, append the result as a `tool` message, and
   go round again so the model can read it. A tool error is handed to the model as text, so it
   can recover.
5. **Guard:** `MAX_ITERATIONS` (6) stops a confused model from looping forever.

`loop.py` is also the debugging baseline: if it works and a LangGraph agent does not, the
problem is the framework wiring, not the model, the MCP server or the tools.

## 4. `graph.py`: the same loop as a LangGraph graph

```
START ──► [model] ──tool call?──yes──► [tools] ──┐
             ▲            │ no                    │
             │            ▼                       │
             └───────────END◄─────────────────────┘ (tools -> model)
```

| Concept | Meaning | Where in `loop.py` |
|---|---|---|
| State (`MessagesState`) | data passed between steps | the `messages` list |
| Node | a step that returns a state update | the model call; the tool-running block |
| Edge | what runs next | going round the `for` loop |
| Conditional edge | choose the next step from the state | `if not reply.tool_calls: return` |
| `recursion_limit` | step cap | `MAX_ITERATIONS` |

`build_graph()` has a comment on each piece saying which lines of `loop.py` it replaces:
`llm.chat_model().bind_tools(tools)` replaces the hand-built tool schemas, the `model` node
replaces the model call, `ToolNode` replaces the `for call in reply.tool_calls:` block, and
`route_after_model` is the "tool call?" check.

**What the framework buys you.** The graph behaves like the loop (same evals, same failures).
The benefit is what you can add without rewriting control flow: checkpoints to pause and resume,
streaming of each step, human approval before a tool runs, and branching.

### Human approval (built)

`make run AGENT=graph APPROVE=true` (or `graph.py --approve` directly) pauses before every tool
call and asks `Approve? [y/N]`.
`build_graph(tools, human_approval=True)` adds one node, `approve`, between `model` and `tools`,
and compiles the graph with an in-memory checkpointer (`InMemorySaver`):

1. `approve` calls `interrupt([...tool calls...])`. The graph stops and its state is saved in
   the checkpointer under the run's `thread_id`.
2. `ainvoke` returns with the pending question in `result["__interrupt__"]`.
3. The caller resumes with `ainvoke(Command(resume=True or False), config)` using the same
   `thread_id`. The value becomes the return value of `interrupt()`.
4. Approved: go to `tools`. Rejected: add a "rejected" tool message for each call and go back
   to `model`, which then answers without the tool.

Things to know:
- The node re-runs from its first line on resume, so nothing before `interrupt()` may have
  side effects.
- The checkpointer is in memory: a paused run survives only while the process lives. A
  persistent one (SQLite or Postgres) would need its own volume or service, so it is left out.
- Approval needs a keyboard, so it runs natively, not through `make run-container`. The evals
  do not use it.
- Every tool is read-only today, and a test fails if a tool without the read-only annotation is
  added ([security.md](security.md)). A tool that changes something must go through this approval step.

## 5. `prebuilt.py`: the shortcut

Both `graph.py` and `prebuilt.py` give the same agent; the difference is who builds it.
`graph.py` writes each piece itself. `prebuilt.py` replaces all of that with one line,
`create_agent(model, tools, system_prompt=...)`, which builds an equivalent graph inside.

| | `graph.py` | `prebuilt.py` |
|---|---|---|
| Agent-building code | about 25 lines (without the approval step) | 1 line |
| Steps visible | every node and edge | hidden in the call |
| Add your own step (e.g. approval) | yes, see above | not without rebuilding it as a graph |

Same model, tools, prompt and limit, so the eval scores are about the same: the shortcut is
shorter, not smarter. Use `prebuilt.py` for ordinary agents, and `graph.py` when you need a
custom step, extra branches or special state.

## 6. Which agent when

| Situation | Use |
|---|---|
| Learning what an agent is, or a LangGraph agent misbehaves | `loop` (no framework in the way) |
| Learning LangGraph, adding a step, approval, branches or custom state | `graph` |
| An ordinary tool-calling agent in your own work | `prebuilt` |

## 7. Libraries and API choices

Many tutorials use `langgraph.prebuilt.create_react_agent` and `langchain-mcp-adapters`. This
repo follows the current docs instead:
- agent shortcut: `langchain.agents.create_agent` (`create_react_agent` still imports in the
  installed version but is the older entry point)
- MCP client: `langchain.mcp.MCPAdapter` from `langchain[mcp]`, marked **beta**;
  `langchain-mcp-adapters` is **archived**. `MCPAdapter` depends on `fastmcp`.
- MCP server: the standalone `fastmcp` 4.1.0 package. Using `fastmcp` on both sides keeps one
  library. `loop.py` uses the `fastmcp` client directly, with no LangChain.
- graph building blocks: `StateGraph`, `MessagesState`, `ToolNode` from `langgraph`
- model: the OpenAI-compatible API everywhere (`src/llm.py`): the `openai` client in `loop.py`
  and for the embeddings, `langchain_openai.ChatOpenAI` with `bind_tools` in `graph.py` and
  `prebuilt.py`, with `use_responses_api=False` (Chat Completions, which Ollama, vLLM and most
  providers serve). Until 2026-12 the repo used Ollama's own API (`ollama` client, `ChatOllama`).
  The temperature is set explicitly (0.8, Ollama's own default), because Ollama's `/v1`
  defaults to 1.0; with it, the eval scores stayed in the same range (reference, "Evals"). The
  `ollama` package is still used, only for the model pin check and `make doctor`.
- approval: `langgraph.types.interrupt` / `Command` and
  `langgraph.checkpoint.memory.InMemorySaver`

Versions are pinned in `uv.lock` (langchain 1.4.x, langgraph 1.2.x); `langchain.mcp` being beta
means expect to revisit it.

All three agents connect through `mcp_client()` in `src/security.py`, which supplies the server
URL, TLS trust and the Keycloak token from environment variables. In plain mode it adds nothing.

## 8. What the model is bad at, and what fixed it

The default `llama3.2:3b` first scored 5/8 to 6/8 on the evals: it often called only
`search_runbooks` for questions that also need `get_pipeline_status`. Three things were tried,
in this order:
1. **A bigger model** (`qwen3:8b`, 5.2 GB): no better, 5/8. Same skipped tool. Model size was
   not the cause.
2. **Better tool descriptions** (what each tool is the only source for): no change, 5/8.
3. **A rule-style system prompt** (`SYSTEM_PROMPT` in `loop.py`): 7/8 to 8/8. The model picked a
   tool from the wording: "what is the *status* of X" called the status tool, but "why did X
   *fail*" sounded like a runbook question. Saying explicitly that "why did it fail" and "which
   stage" are status questions fixed it.

The lesson: look at which tool was (not) called and why before reaching for a bigger model. The
LangGraph versions share the prompt, so all three agents improve together. This is why the repo
has evals: you cannot judge an agent by reading one answer. Caveat: eight questions and one small
model is a smoke test, and a prompt tuned on these questions may overfit them ([production-gaps.md](production-gaps.md), section 8).
