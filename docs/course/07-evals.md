# Part 7: Evals: measuring an agent

> **Part 7 of 14** · Stage 3: The agent · About 20 min · Before this: [Part 6](06-agent-loop.md) · [All parts](README.md)

**Why:** you can't judge an agent by one answer, because answers vary. An **eval** is a fixed
set of questions with checks, run many times. Think of it as a test suite for behaviour that
isn't deterministic.

## Step 7.1: Run the evals

**Do:** open `evals/questions.jsonl`. Each line is a question, the tools that must be called,
and words that must appear in the answer. Then run:
```
make eval AGENT=loop
```

**You should see:** one `PASS` or `FAIL` line per question, then something like
`loop: 7/8 passed`. For each failure, it prints which tools were called and what was missing.
Run it twice: the score can change. Below 8/8, `make` adds a line like
`make: *** [Makefile:...: eval] Error 1`: that only means "not every question passed", the same
way a failing test suite exits with an error. It is not a crash.

## Step 7.2: Break it on purpose

**Do:**
1. In `src/agent/loop.py`, replace the whole `SYSTEM_PROMPT = ( ... )` block with:
   ```
   SYSTEM_PROMPT = "You are a helpful assistant."
   ```
2. Run `make eval AGENT=loop` twice.
3. Put the original back: `git restore src/agent/loop.py`

**You should see:** a lower score, often 4 to 6 out of 8. The failures show a tool that wasn't
called: the model picks one tool where the question needs the other, or both. For example,
"how do I fix a Terraform state lock" answered from the pipeline status, without searching the
runbooks.

**What happened:** the rules in the system prompt tell the small model which tool fits which
wording. [Deep dive: agents](../deep-dives/agents.md), section 8, tells the story: a bigger model didn't fix it, and
clearer rules did.

**Check yourself:** an agent scores 8/8 once. Is it done?

<details><summary>Answer</summary>

No. Run it several times and look at the range. Eight questions is a smoke test, not proof, and
a prompt tuned on these eight questions may do worse on others.
</details>

> **At work:** Evals are the CI gate for an agent: run them on every change to the prompt, the model
> or a tool, like unit tests. Real suites have hundreds of cases, many taken from real incidents,
> and often use a second model as a grader for answers that can't be checked with a string
> match.

---

**Next:** [Part 8: LangGraph](08-langgraph.md) → · ← [Part 6](06-agent-loop.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [agents, section 8: what tuning taught](../deep-dives/agents.md).
