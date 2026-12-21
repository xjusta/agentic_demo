# Part 4: RAG: searching documents by meaning

> **Part 4 of 14** · Stage 2: The building blocks · About 25 min · Before this: [Part 3](03-tools.md) · [All parts](README.md)

**Why:** the second tool, `search_runbooks`, answers "what should I do?" from the team's
runbooks in `data/corpus/`. It uses **RAG** (retrieval-augmented generation): first find the
relevant text (retrieval), then give it to the model so it answers from that text (augmented
generation).

## Step 4.1: Turn text into numbers

An **embedding** is a list of numbers that represents what a text means. Texts with similar
meaning get similar numbers, even when they share no words. A second, small model,
`nomic-embed-text`, makes them.

**Do:**
```
curl -s http://127.0.0.1:11435/v1/embeddings -d '{"model": "nomic-embed-text", "input": "deploy failed"}' \
  | python3 -c 'import json,sys; v=json.load(sys.stdin)["data"][0]["embedding"]; print(len(v), "numbers, first five:", v[:5])'
```
This is the embeddings half of the same OpenAI-compatible API as in [Part 2](02-language-model.md).

**You should see:** `768 numbers, first five: [...]`. Each text becomes a point in a
768-dimensional space, and "close" points have similar meanings.

## Step 4.2: See how the runbooks were loaded

**Do:** open `data/corpus/deploy-failures.md`, then `src/rag/ingest.py`.

**What happened:** `make ingest` did this in [Step 1.3](01-setup.md#step-13-start-everything-in-plain-mode):
1. Split each runbook into **chunks**, one per `##` section, each starting with its title.
2. Turned every chunk into an embedding.
3. Stored chunk and embedding in **Qdrant**, a **vector database**: a database whose main query
   is "give me the stored items closest to this point".

## Step 4.3: Search

`make` loads `.env` for you, but a direct `uv run` doesn't. Load it once in each new terminal:
```
set -a; source .env; set +a
```

**Do:**
```
PYTHONPATH=src uv run python -c '
from tools import search_runbooks
for hit in search_runbooks("pods stuck in ImagePullBackOff", 2):
    print(hit["score"], hit["title"], "|", hit["snippet"][:70])'
```

**You should see:** two chunks from "Deployment failures", each with a score around 0.6. A
higher score means closer in meaning.

**Do:** search with words that don't appear in any runbook but mean something similar, for
example `"the container image could not be downloaded"`.

**You should see:** the same runbook. Keyword search would miss it; meaning-based search finds
it.

## Step 4.4: Add your own runbook

**Do:**
1. Create `data/corpus/disk-full.md`:
   ```
   # Build agent disk full

   ## Symptoms
   Jobs fail with "No space left on device" on the build agents.

   ## Fix
   Run `docker system prune -af` on the agent, then rerun the job.
   ```
2. Load it: `make ingest`. The log says one more file and more chunks than before.
3. Ask the agent: `make run Q="Builds fail with No space left on device. What should I do?"`

**You should see:** `tools: ['search_runbooks']` and an answer built on your new runbook: it
names "Build agent disk full" or `disk-full.md`. Run it a few times. Sometimes the answer
quotes your fix (`docker system prune -af`), and often a 3B model only paraphrases it ("free up
disk space"). Now and then it even prints a tool request as plain text instead of calling the
tool. The search worked every time; what the small model does with the result varies. That gap
is what [Part 7](07-evals.md) measures.

**What happened:** you taught the agent something new without touching the model. That is the
main appeal of RAG: change the documents, and the answers change.

**Do:** clean up, then reload:
```
rm data/corpus/disk-full.md
make ingest
```

**Check yourself:** why does each chunk start with its runbook's title?

<details><summary>Answer</summary>

A chunk such as "Fix: rerun the stage" means nothing on its own. With the title in front, both
the search and the model know which problem the fix belongs to.
</details>

> **At work:** The documents are in Confluence, SharePoint, a Git repo or old incident tickets. The
> vector store is often pgvector (Postgres), OpenSearch or a managed search service, sometimes
> Qdrant itself. The search is the easy part. The hard parts are keeping the index in step with
> the documents, and making sure the agent only finds what the person asking may read.

---

**Next:** [Part 5: MCP](05-mcp.md) → · ← [Part 3](03-tools.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md).
