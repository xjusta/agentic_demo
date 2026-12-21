# Part 8: LangGraph: the same agent as a graph

> **Part 8 of 14** · Stage 3: The agent · About 30 min · Before this: [Part 7](07-evals.md) · [All parts](README.md)

**Why:** **LangGraph** is a framework for building agents as graphs: boxes (**nodes**) for steps
and arrows (**edges**) for what comes next. It builds the same loop, but adds features that are
hard to bolt onto a `for` loop: pausing, resuming and human approval.

## Step 8.1: Compare the loop and the graph

**Do:** open `src/agent/loop.py` and `src/agent/graph.py` side by side. In `build_graph`, each
piece has a comment saying which lines of `loop.py` it replaces.

| In the graph | In the loop |
|---|---|
| state (`MessagesState`) | the `messages` list |
| node `model` | the model call |
| node `tools` (`ToolNode`) | the `for call in reply.tool_calls:` block |
| conditional edge `route_after_model` | `if not reply.tool_calls: return` |
| `recursion_limit` | `MAX_ITERATIONS` |

**Do:**
```
make run AGENT=graph Q="Why did build-api fail?"
make eval AGENT=graph
```

**You should see:** the same behaviour and a similar score. The framework doesn't make the agent
smarter; it makes it easier to extend.

## Step 8.2: Approve each tool call by hand

**Do:**
```
make run AGENT=graph APPROVE=true Q="Why did build-api fail?"
```
When it asks `Approve? [y/N]`, type `y`. Run it again and type `n` each time it asks.

**You should see:**
- **With `y`:** the normal answer.
- **With `n`:** the model may ask for another tool. Then it either says it doesn't have the
  information or, quite often with a 3B model, invents an answer anyway, sometimes "according
  to the runbooks" it never received. The `tools:` line lists every tool the model *asked*
  for, approved or not.

Look at what `approve` sends back on a refusal: "Rejected by the user. Do not retry; answer
without this tool." The model was told, and still made something up. Approval stops a tool
from *running*; it does nothing to make the answer true. For that you need the tools, and the
evals of [Part 7](07-evals.md).

**What happened:** `APPROVE=true` adds one node, `approve`, between `model` and `tools`.
It calls `interrupt()`, which pauses the graph and saves its state. Your answer resumes it. That
is how you'd put a human in front of a tool that changes something, such as restarting a
deployment. [Deep dive: agents](../deep-dives/agents.md), section 4, has the details.

## Step 8.3: The one-line version

**Do:** open `src/agent/prebuilt.py`, then run:
```
make run AGENT=prebuilt Q="Why did build-api fail?"
```

**What happened:** `create_agent(model, tools, system_prompt=...)` builds the graph from Step
8.1 for you, in one line. Use it for ordinary agents, and `graph.py` when you need a custom step
such as approval.

## Step 8.4: Compare all three

**Why:** the three agents share the same model, tools, prompt and limit. So any difference you
measure comes from how they're built, or from chance.

**Do:**
1. Ask each agent the same two-tool question:
   ```
   make run AGENT=loop     Q="deploy-web failed. Which stage failed, and how do I roll back?"
   make run AGENT=graph    Q="deploy-web failed. Which stage failed, and how do I roll back?"
   make run AGENT=prebuilt Q="deploy-web failed. Which stage failed, and how do I roll back?"
   ```
2. Run the evals twice for each agent, and write the scores down:
   ```
   make eval AGENT=loop
   make eval AGENT=graph
   make eval AGENT=prebuilt
   ```
   | Agent | Run 1 | Run 2 |
   |---|---|---|
   | loop | | |
   | graph | | |
   | prebuilt | | |
3. Run one agent in a container instead of on your machine:
   ```
   make run-container AGENT=prebuilt Q="Why did build-api fail?"
   ```

**You should see:**
- **Step 1:** all three call `['get_pipeline_status', 'search_runbooks']`, with differently
  worded answers.
- **Step 2:** scores between about 5/8 and 8/8 for every agent, changing between runs. Below
  8/8, `make` ends with `Error 1`, as in [Part 7](07-evals.md#step-71-run-the-evals).
- **Step 3:** the same kind of answer. The first run builds the agent's image, which takes a
  minute.

**What happened:** the frameworks didn't make the agent smarter or worse. They change how much
code you write and what you can add, such as the approval step that only `graph` has. The
container runs the same code with the same settings from `.env`. That's how you'd ship an agent.

Why the course runs agents on your machine anyway: you change the code and run it again in
seconds, with no image to rebuild, and you can add a `print` or use a debugger. The containers are
for the long-running services the agent calls. An agent that serves other people (a chat bot, a
scheduled job) runs as a container on a server; `make run-container` is that setup on your laptop.

**Using each agent, from now on.** Only `AGENT=` changes:

| What | `loop` | `graph` | `prebuilt` |
|---|---|---|---|
| Ask one question | `make run Q="..."` | `make run AGENT=graph Q="..."` | `make run AGENT=prebuilt Q="..."` |
| Same, in a container | `make run-container Q="..."` | `make run-container AGENT=graph Q="..."` | `make run-container AGENT=prebuilt Q="..."` |
| Run the evals | `make eval` | `make eval AGENT=graph` | `make eval AGENT=prebuilt` |
| Approve tool calls | not available | `make run AGENT=graph APPROVE=true Q="..."` | not available |

The same table, with the commands without `make`, is in
[reference: run the agents](../reference/commands.md#run-the-agents).

**Check yourself:** the scores were graph 8/8, loop 7/8, prebuilt 7/8. Which agent is best?

<details><summary>Answer</summary>

None, on this evidence. The difference is one question, and a single agent moves by one or two
questions between runs. To tell agents apart you'd need many more runs and questions. Choose by
what you need to build instead: `prebuilt` for an ordinary agent, `graph` for custom steps, and
`loop` to understand or debug.
</details>

**Check yourself:** an agent built with LangGraph gives wrong answers. What do you run first?

<details><summary>Answer</summary>

`AGENT=loop` with the same question. If the loop works, the problem is in the graph wiring. If
it fails too, look at the model, the prompt or the tools.
</details>

> **At work:** You will meet LangGraph, and also LlamaIndex, CrewAI and the agent SDKs from the model
> vendors. The ideas you just used carry over to all of them: state, a tool step, routing after
> the model, checkpoints, and a human approval step. When one misbehaves, the trick from this
> part still works: reproduce it with a plain loop.

---

**Next:** [Part 9: Secure mode](09-secure-mode.md) → · ← [Part 7](07-evals.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [agents, sections 4 to 7](../deep-dives/agents.md).
