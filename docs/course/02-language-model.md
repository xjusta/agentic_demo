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
curl -s http://127.0.0.1:11435/api/chat -d '{
  "model": "llama3.2:3b", "stream": false,
  "messages": [{"role": "user", "content": "In one sentence: what is a CI pipeline?"}]
}'
```

**You should see:** a JSON reply. Its `message.content` is a reasonable one-sentence answer.

**Do:** run the same command again.

**You should see:** a different wording. Models pick each word with some randomness, so the
same question rarely gives the same answer twice. Keep this in mind: it is why [Part 7](07-evals.md) exists.

## Step 2.2: Ask it about *your* systems

**Do:**
```
curl -s http://127.0.0.1:11435/api/chat -d '{
  "model": "llama3.2:3b", "stream": false,
  "messages": [{"role": "user", "content": "Why did our build-api pipeline fail?"}]
}'
```

**You should see:** either "I don't have access to your systems" or, worse, a confident
invented answer.

**What happened:** the model only knows the text it was trained on. It has never seen your CI
system, and it cannot run anything or look anything up. Making up a plausible answer is called
**hallucination**. The rest of this repo is about fixing that: give the model a way to fetch
real data (**tools**), and code that runs those tools for it (an **agent**).

## Step 2.3: Find the parts in the code

**Do:** open these and skim them. You don't need to understand every line.
- `compose.yaml`, service `ollama`: the model server. It has no published port.
- `src/ollama/Caddyfile`: the proxy. It lists the only API paths it lets through.

**Check yourself:** you just called `http://127.0.0.1:11435`, but `ollama` publishes no port.
What answered?

<details><summary>Answer</summary>

`ollama-proxy` (Caddy) answered. It publishes port 11435 and forwards allowed paths such as
`/api/chat` to `ollama` over an internal Docker network. Ollama itself is unreachable from
your machine.
</details>

> **At work:** The model is rarely on your laptop. It runs on a GPU server (usually vLLM) or behind a
> hosted API (Azure OpenAI, AWS Bedrock, Google Vertex AI, Anthropic, OpenAI). The request has the
> same shape as the `curl` above: messages in, one message out. What changes is the URL, the
> login and the price per token. The lesson does not change: the model knows nothing about
> *your* systems. Why this course uses Ollama, and what moving to those looks like:
> [Part 13](13-from-demo-to-real-work.md).

---

**Next:** [Part 3: Tools](03-tools.md) → · ← [Part 1](01-setup.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md).
