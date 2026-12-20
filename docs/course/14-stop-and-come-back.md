# Part 14: Stop, clean up, come back

> **Part 14 of 14** · Stage 5: Beyond the laptop · About 5 min · Before this: [Part 13](13-from-demo-to-real-work.md) · [All parts](README.md)

## Taking a break

**Do:** `make down`. It stops the containers and keeps the models and the runbook data.

## Coming back

**Do:**
```
make up
make doctor
```

**You should see:** `make up` starts everything again in the mode you left it in. `make doctor`
checks each piece in course order and ends with `All good`, or stops at the first problem with
the command that fixes it and the part that explains it. Then continue from the
[list of parts](README.md).

In a new terminal, load `.env` before any direct `uv run` command
([Step 4.3](04-rag.md#step-43-search)).

## Done for good

**Do:** `make clean`. It also deletes the models and the vector data (about 2.3 GB to download
again). To remove everything the repo put on your machine (images, `.env`, secrets, `.venv`,
git hooks), and leave the folder like a fresh clone: `make reset`. It lists what it deletes and
asks first. More on what is stored where, and on secrets:
[reference: state and teardown](../reference/commands.md#state-and-teardown).

## Where to go next

You've finished the course. From here, nothing is numbered: read what you need.

- [Reference](../reference/commands.md): every command and switch, for working on your own.
- Deep dives:
  - [agents](../deep-dives/agents.md): the three agents in depth, and what tuning taught.
  - [security](../deep-dives/security.md) and [request flows](../deep-dives/request-flows.md):
    every layer, and who talks to whom with which credential.
  - [portability](../deep-dives/portability.md): a remote host, Kubernetes, GPUs.
  - [production gaps](../deep-dives/production-gaps.md): what production would still need.
- Build something yourself. Each idea uses one part of the course:
  - Add a third tool, for example `get_recent_deploys`, to `src/tools/` and `server.py`
    ([Parts 3 and 5](03-tools.md)).
  - Add an eval question for it to `evals/questions.jsonl` ([Part 7](07-evals.md)).
  - Put the new tool behind the approval step in `graph.py` ([Part 8](08-langgraph.md)).
  - Point the agents at an OpenAI-compatible endpoint ([Part 13](13-from-demo-to-real-work.md)).

---

← [Part 13](13-from-demo-to-real-work.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md).
