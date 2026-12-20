# Part 3: Tools: functions the model can ask for

> **Part 3 of 14** · Stage 2: The building blocks · About 15 min · Before this: [Part 2](02-language-model.md) · [All parts](README.md)

**Why:** a **tool** is how a model gets real data. The model never runs a tool itself. It can
only reply with a request: "please call `get_pipeline_status` with `pipeline=build-api`". Your
code runs the function and gives the result back to the model as text.

## Step 3.1: Run a tool yourself

**Do:**
```
PYTHONPATH=src uv run python -c 'from tools import get_pipeline_status; print(get_pipeline_status("build-api"))'
```

**You should see:**
```
{'pipeline': 'build-api', 'status': 'failed', 'last_run': '2026-10-10T08:42:00Z', 'failed_stage': 'unit-tests'}
```

**What happened:** that is a plain Python function. Nothing about it is AI. `PYTHONPATH=src`
tells Python where the repo's code is.

## Step 3.2: Read the tool as the model sees it

**Do:** open `src/tools/pipeline_status.py` and read the docstring of `get_pipeline_status`.

**What happened:** the model never sees your code. It sees only the tool's **name**, its
**description** (the docstring) and its **parameters** (built from the type hints). From those
three it decides whether to call the tool and with which arguments. A vague docstring means
wrong tool choices. That is why this docstring says *"This is the ONLY source for that: runbooks
cannot tell you."*: it is written for the model, not for a human.

**Do:** try a pipeline that doesn't exist:
```
PYTHONPATH=src uv run python -c 'from tools import get_pipeline_status; print(get_pipeline_status("nope"))'
```

**You should see:** `status: unknown`. The function doesn't raise an error, so the model can
read the result and tell the user, instead of the program crashing.

**Check yourself:** the model chooses the `pipeline` argument. Why does the function check it
against a regular expression?

<details><summary>Answer</summary>

Anything the model produces is untrusted input, like form data from a web user. Today the name
only indexes a dictionary, but a real CI integration would put it in a URL or an API call.
Validate it before that happens.
</details>

> **At work:** Tools wrap your real systems: the CI API (GitHub Actions, GitLab, Jenkins), the cloud
> provider, the ticket system, the monitoring. The rules from this part are the job: write the
> description for the model, validate every argument the model chooses, return errors as data,
> and start read-only.

---

**Next:** [Part 4: RAG](04-rag.md) → · ← [Part 2](02-language-model.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md).
