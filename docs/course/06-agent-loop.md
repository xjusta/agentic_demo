# Part 6: The agent: a loop around the model

> **Part 6 of 14** · Stage 3: The agent · About 20 min · Before this: [Part 5](05-mcp.md) · [All parts](README.md)

**Why:** now put Parts [2](02-language-model.md) to [5](05-mcp.md) together. An **agent** is a loop:

```
question ──► model ──► did it ask for a tool? ──no──► final answer
               ▲                  │ yes
               └── tool result ◄──┘ run the tool
```

## Step 6.1: Read the whole agent

**Do:** open `src/agent/loop.py`. Read `run_agent` from top to bottom. It is about 40 lines of logic, and
the comments number the steps.

**What happened:** there's no framework. It does these steps:
1. Lists the tools over MCP.
2. Sends the conversation plus the tool list to the model.
3. Returns the reply if it contains no tool request.
4. Otherwise runs each requested tool, adds the result to the conversation, and goes back to 2.

`MAX_ITERATIONS = 6` stops a confused model from looping forever.

Read `SYSTEM_PROMPT` too. A **system prompt** is a hidden first message that tells the model its
role and rules. The **prompt** is everything the model receives.

## Step 6.2: Watch it choose tools

`make run` without `AGENT=` runs this loop agent; `make run AGENT=loop` is the same thing. Parts 7
and later use `AGENT=` to pick the other two agents.

**Do:** run each question and compare the `tools:` line:
```
make run Q="Is nightly-tests passing?"
make run Q="What should I do when pods show ImagePullBackOff?"
make run Q="deploy-web failed. Which stage failed, and how do I roll back?"
make run Q="What is the status of the foo-bar pipeline?"
```

**You should see:**
- **First question:** only `get_pipeline_status`.
- **Second question:** only `search_runbooks`.
- **Third question:** both tools.
- **Fourth question:** `get_pipeline_status`, then an answer saying the pipeline is unknown.

The model chose the tools from your wording. Run one question a few times: sometimes it picks
differently. That's the randomness from [Step 2.1](02-language-model.md#step-21-talk-to-the-model-directly).

**Check yourself:** where in `loop.py` does the model "run" a tool?

<details><summary>Answer</summary>

Nowhere. The model only returns `tool_calls` (an ID, a name and arguments as a JSON string). The
loop parses the arguments, runs `mcp.call_tool(...)`, and appends the result as a message with
role `tool` and the same `tool_call_id`, so the model knows which request it answers.
</details>

> **At work:** Every agent framework and platform has this loop inside. When an agent in production
> misbehaves, debugging means reading what this loop saw: what the model was given, what it
> asked for, what came back. Tracing tools (LangSmith, Langfuse, OpenTelemetry-based ones) record
> exactly these messages.

---

**Next:** [Part 7: Evals](07-evals.md) → · ← [Part 5](05-mcp.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [agents, section 3: the loop](../deep-dives/agents.md).
