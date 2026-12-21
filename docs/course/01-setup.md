# Part 1: Set up

> **Part 1 of 14** · Stage 1: Get ready · About 30 min, mostly downloading · Before this: [Part 0](00-prerequisites.md) · [All parts](README.md)

## Step 1.1: Get the code

**Do:** clone into your Linux home folder. On WSL, never under `/mnt/c/...`: file permissions
don't work there, and the secret files in [Part 9](09-secure-mode.md) need them.
```
mkdir -p ~/projects && cd ~/projects
git clone <this repository's URL>
cd <the folder it created>
uv sync
```

**You should see:** `uv sync` downloads Python 3.14.11 and the libraries, then finishes without
errors.

**What happened:** uv read `.python-version` (which Python to use) and `uv.lock` (the exact
version of every library) and built a virtual environment in `.venv/`. Everyone who runs this
gets the same versions.

## Step 1.2: Meet the Makefile

**Why:** every command in this course is `make <something>`. Knowing what `make` does means no
command is a black box: you can always look up what one runs.

**Do:**
```
make
```

**You should see:** a list of targets, one line each, starting with `help`, `start` and `doctor`.
A bare `make` only prints this list; it never starts anything.

**What happened:** `make` read the `Makefile` in this folder. A Makefile is a list of named
recipes, called **targets**: a name, a `##` comment (the line you just saw in the list), then the
shell commands that run when you type `make <name>`. For example, `make down` runs one command:
```
down:          ## stop containers (volumes are kept)
	$(COMPOSE) down
```
`$(COMPOSE)` is a variable, here `docker compose`. Three things to know:
- **Variables on the command line:** `make start MODE=plain` or `make run Q="..."` sets a
  variable for that one run. The defaults come from `.env` (next step) and the top of the Makefile.
- **Targets run other targets:** `make start` runs `up`, `pull-models` and `ingest` for you.
  Each one also works on its own.
- **Look before you run:** `make -n down` prints `docker compose down` without running it. Or
  open the `Makefile`: most targets are a few lines.

## Step 1.3: Start everything in plain mode

**Why:** the repo has two modes. **Plain mode** has no encryption and no logins, so nothing
gets in your way while you learn how the agent works. You switch to **secure mode** in [Part 9](09-secure-mode.md),
once you know what is being secured. Both modes are safe on your own machine: every port listens
only on `127.0.0.1`.

**Do:**
```
make start MODE=plain
```

The first run takes 10 to 30 minutes, mostly downloading. Later runs take seconds.

**You should see:** at the end, `Ready. Try: make run Q="Why did build-api fail?"   (lost? make doctor)`.

**What happened:** `make start` ran four steps in order:
1. Copied `.env.plain.example` to `.env`. `.env` holds all the settings, and `make` reads it
   every time.
2. `make up`: built and started the containers, then waited until all were healthy.
3. `make pull-models`: downloaded two AI models, about 2.3 GB ([Part 2](02-language-model.md) explains what they are).
   It then checked them against `models.lock`, like checking a container image digest.
4. `make ingest`: loaded the runbooks from `data/corpus/` into a database ([Part 4](04-rag.md)).

`MODE=plain` picked the mode. The other switch, `GPU=true`, is optional and for NVIDIA GPUs
only; it comes in [Part 12](12-gpu-and-other-models.md). All the details of `make start`:
[reference: set up and start](../reference/commands.md#set-up-and-start).

## Step 1.4: Look at what is running

**Do:**
```
docker compose ps
make mode
```

**You should see:** four containers, all `healthy`: `ollama`, `ollama-proxy`, `vector-db` and
`mcp-server`. `make mode` prints `COMPOSE_FILE=compose.yaml`, which means plain mode.

| Container | What it is | Explained in |
|---|---|---|
| `ollama` | runs the AI models | [Part 2](02-language-model.md) |
| `ollama-proxy` | a gate in front of `ollama`: only allowed calls get through | Parts [2](02-language-model.md) and [9](09-secure-mode.md) |
| `vector-db` | Qdrant, a database that searches by meaning | [Part 4](04-rag.md) |
| `mcp-server` | serves the agent's tools over HTTP | [Part 5](05-mcp.md) |

## Step 1.5: Ask your first question

**Do:**
```
make run Q="Why did build-api fail?"
```

**You should see:** after a few seconds:
```
tools: ['get_pipeline_status']

The build-api pipeline failed in the unit-tests stage.
```
The wording varies from run to run. A warning that mentions `LangChainBetaWarning`, or Qdrant's
`Failed to obtain server version`, is harmless; ignore it in every step.

**What happened:** an **agent** read your question, decided it needed the pipeline's status,
called a tool to get it, and wrote an answer from the result. The rest of this guide takes that
one sentence apart. The agent itself isn't one of the four containers: `make run` starts it on
your machine, as a Python process in `.venv`, and it reaches the containers through their
`127.0.0.1` ports. [Part 8](08-langgraph.md) runs the same code in a container too.

The pipelines are mock data. These five exist:

| Pipeline | Status | Failed stage |
|---|---|---|
| `build-api` | failed | `unit-tests` |
| `deploy-web` | failed | `deploy` |
| `infra-terraform` | failed | `terraform-plan` |
| `nightly-tests` | passed | |
| `payments-release` | running | |

---

**Next:** [Part 2: A language model on its own](02-language-model.md) → · ← [Part 0](00-prerequisites.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md).
