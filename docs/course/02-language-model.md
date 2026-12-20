# Part 2: A language model on its own

> **Part 2 of 14** · Stage 2: The building blocks · About 15 min · Before this: [Part 1](01-setup.md) · [All parts](README.md)

**Why:** before adding anything around it, see what the model can and cannot do by itself.

## Step 2.1: Talk to the model directly

A **large language model (LLM)** is a program that takes text and continues it. You give it a
conversation, and it writes the next message. It learned how to do that from a huge amount of
text. Everything it "knows" is stored in a file of numbers called the **weights**. Here the
model is `llama3.2:3b`: the Llama 3.2 model with 3 billion numbers, about 2 GB.
**Ollama** is the server that loads the weights and answers HTTP requests, much as a database
server answers queries.

**Do:** send a chat request straight to the model, through the proxy:
```
curl -s http://127.0.0.1:11435/v1/chat/completions -d '{
  "model": "llama3.2:3b",
  "messages": [{"role": "user", "content": "In one sentence: what is a CI pipeline?"}]
}'
```

**You should see:** a JSON reply. The answer is in `choices[0].message.content`, a reasonable
one-sentence answer. `usage` says how many **tokens** (pieces of words) went in and came out:
hosted APIs bill by those.

**What happened:** you used the **OpenAI-compatible API**: `/v1/chat/completions`, a list of
messages in, one message out. OpenAI defined it, and now almost every model server and hosted
API accepts it: Ollama, vLLM, and most cloud providers. Everything in this repo talks to the
model this way (`src/llm.py`), so the same code would work against those servers too
([Part 13](13-from-demo-to-real-work.md)). Ollama also has an API of its own (`/api/chat`); the
proxy blocks it, because nothing here needs it.

**Do:** run the same command again.

**You should see:** a different wording. Models pick each word with some randomness, so the
same question rarely gives the same answer twice. Keep this in mind: it is why [Part 7](07-evals.md) exists.

**Do:** turn the randomness down. **Temperature** sets it: 0 means "always pick the likeliest
next word". Run this twice; it prints only the answer:
```
curl -s http://127.0.0.1:11435/v1/chat/completions -d '{
  "model": "llama3.2:3b", "temperature": 0,
  "messages": [{"role": "user", "content": "In one sentence: what is a CI pipeline?"}]
}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["choices"][0]["message"]["content"])'
```

**You should see:** two answers that are the same, or almost the same. Even 0 is no guarantee:
on the same machine a few words can still differ. The agents use 0.8, set in `src/llm.py`; the
comment there says why it is always set explicitly, never left to the server.

## Step 2.2: Ask it about *your* systems

**Do:**
```
curl -s http://127.0.0.1:11435/v1/chat/completions -d '{
  "model": "llama3.2:3b",
  "messages": [{"role": "user", "content": "Why did our build-api pipeline fail?"}]
}'
```

**You should see:** "I don't have access to your systems", generic troubleshooting advice
that could fit any pipeline, or, worst, a confident invented answer. None of them knows *your*
build-api.

**What happened:** the model only knows the text it was trained on. It has never seen your CI
system, and it cannot run anything or look anything up. Making up a plausible answer is called
**hallucination**. The rest of this repo is about fixing that: give the model a way to fetch
real data (**tools**), and code that runs those tools for it (an **agent**).

## Step 2.3: Find the parts in the code

**Do:** open these and skim them. You don't need to understand every line.
- `compose.yaml`, service `ollama`: the model server. It has no published port.
- `src/ollama/Caddyfile`: the proxy. It lists the only API paths it lets through.
- `src/llm.py`: how every part of the repo reaches the model: a URL, a key and a temperature,
  from `.env` (the containers get theirs from the Compose files).

**Check yourself:** you just called `http://127.0.0.1:11435`, but `ollama` publishes no port.
What answered?

<details><summary>Answer</summary>

`ollama-proxy` (Caddy) answered. It publishes port 11435 and forwards allowed paths such as
`/v1/chat/completions` to `ollama` over an internal Docker network. Ollama itself is unreachable from
your machine.
</details>

> **At work:** The model is rarely on your laptop. It runs on a GPU server (usually vLLM) or behind a
> hosted API (Azure OpenAI, AWS Bedrock, Google Vertex AI, Anthropic, OpenAI). The request has the
> same shape as the `curl` above, and is often exactly the same `/v1/chat/completions` call. What
> changes is the URL, the login and the price per token. The lesson does not change: the model knows nothing about
> *your* systems. Why this course uses Ollama, and what moving to those looks like:
> [Part 13](13-from-demo-to-real-work.md).

---

**Next:** [Part 3: Tools](03-tools.md) → · ← [Part 1](01-setup.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md).
