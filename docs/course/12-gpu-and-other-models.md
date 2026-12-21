# Part 12: Optional: GPU and other models

> **Part 12 of 14** · Stage 5: Beyond the laptop · About 20 min · Before this: [Part 11](11-tests-and-supply-chain.md) · [All parts](README.md)

## Use an NVIDIA GPU

> **Optional, NVIDIA GPUs only.** This section needs an NVIDIA graphics card, its driver
> (`nvidia-smi` works) and the NVIDIA Container Toolkit, on Linux or WSL2. AMD, Intel and Apple
> GPUs are not supported. No NVIDIA GPU? Skip to [Try another model](#try-another-model):
> the whole course works on the CPU, only more slowly.

On a CPU an answer takes 2 to 15 seconds; with a GPU it is several times faster.

**Do:** install the NVIDIA Container Toolkit first ([portability, "GPU"](../deep-dives/portability.md#gpu-a-switch-is-built-and-tested-on-one-machine)), then:
```
make start GPU=true
```
Check that it worked: ask a question, then run `docker compose exec ollama ollama ps`. It should
say `100% GPU`. Go back with `make start GPU=false`.

## Try another model

**Do:**
1. In `.env`, set `CHAT_MODEL=qwen3:8b` (or another tool-capable model from
   https://ollama.com/library).
2. `make pull-models`. It downloads the model, then reports it as `NOT PINNED`, because it isn't
   in `models.lock`, and `make` ends with `Error 1`. That's on purpose: a model is a dependency,
   and you review it before you trust it.
3. Ask the question from [Part 1](01-setup.md) with the new model, then with the default one.
   A variable on the command line wins over `.env` for that one run
   ([Step 1.2](01-setup.md#step-12-meet-the-makefile)):
   ```
   make run Q="Why did build-api fail?"
   make run CHAT_MODEL=llama3.2:3b Q="Why did build-api fail?"
   ```
   Compare the two: which tools each one called, whether it names the cause, and how long it
   took.
4. `make pin-models` records it, then `make eval AGENT=loop` scores it on all 8 questions.
   Compare with the default's score from [Part 7](07-evals.md) (`loop: 7/8 passed`).

A bigger model needs more disk and memory. `qwen3:8b` is about 5 GB on top of the 6 GB from
[Part 0](00-prerequisites.md), and it may need more than the default `OLLAMA_MEM_LIMIT` (`8g`):
raise it in `.env`, then run `make up`. With only 8 GB for Docker (or for WSL), stay with a
smaller model.

To go back, set `CHAT_MODEL=llama3.2:3b` again, and run `git restore models.lock` if you
pinned. The model stays on disk until you remove it:
`docker compose exec ollama ollama rm qwen3:8b`.

> **At work:** GPUs live on dedicated nodes (in Kubernetes, with NVIDIA's device plugin), and
> serving many users at once is vLLM's job, not Ollama's. Choose a model by its eval score and
> its cost on *your* questions, not by a leaderboard.

---

**Next:** [Part 13: From this demo to real work](13-from-demo-to-real-work.md) → · ← [Part 11](11-tests-and-supply-chain.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [portability, GPU](../deep-dives/portability.md).
