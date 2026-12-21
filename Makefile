# Targets for the demo. Config comes from .env (copy .env.example) if present.
-include .env
export

COMPOSE ?= docker compose
# Secure mode with Keycloak by default (docs/deep-dives/security.md). .env.plain.example drops all security
# (docs/deep-dives/security.md, "Which mode when").
COMPOSE_FILE ?= compose.yaml:compose.secure.yaml
# In secure mode, these targets first make sure secrets exist. Plain mode skips it.
NEEDS_SECRETS := $(if $(findstring compose.secure.yaml,$(COMPOSE_FILE)),secrets)
CHAT_MODEL ?= llama3.2:3b
EMBED_MODEL ?= nomic-embed-text

# GPU switch (docs/deep-dives/portability.md, "GPU"): GPU=true runs Ollama with the NVIDIA container runtime. compose.yaml
# reads OLLAMA_RUNTIME (default runc = CPU). Set it in .env or on the command line; make start
# and make mode write the effective value into .env, so it survives a mode switch.
GPU ?= false
export OLLAMA_RUNTIME := $(if $(filter true,$(GPU)),nvidia,runc)
CHECK_GPU = $(if $(filter-out true false,$(GPU)),$(error GPU must be true or false, not '$(GPU)'))
SET_GPU = { grep -q '^GPU=' .env && sed -i 's/^GPU=.*/GPU=$(GPU)/' .env || echo 'GPU=$(GPU)' >> .env; }

.PHONY: help start doctor up down mode gpu-check pull-models pin-models ingest mcp run run-container eval clean reset lint secrets secrets-status secrets-rotate sbom scan secret-scan hooks check-config

# Security modes (docs/deep-dives/security.md, "Which mode when"): MODE=keycloak|plain, for `make start` / `make mode`
MODE_FILE_keycloak := .env.example
MODE_FILE_plain    := .env.plain.example
CHECK_MODE = $(if $(MODE),$(if $(MODE_FILE_$(MODE)),,$(error Unknown MODE '$(MODE)'. Use keycloak or plain)))
# Names set by the current .env, read now, before a mode switch replaces the file.
ENV_VARS := $(shell sed -n 's/^\([A-Za-z_][A-Za-z0-9_]*\)=.*/\1/p' .env 2>/dev/null)
# Switch to the mode file $(1): stop the current mode with its own .env (--remove-orphans also
# stops services the new mode lacks, e.g. keycloak), keep the old .env as .env.bak, copy the new
# one. Volumes (models, vectors) are kept and shared by all modes.
SWITCH_TO = $(COMPOSE) down --remove-orphans && \
	{ [ ! -f .env ] || { cp .env .env.bak && echo "Kept the old .env as .env.bak"; }; } && \
	cp $(1) .env && echo "Switched: $(1) -> .env"
# A fresh make for the new mode. `env -u` drops what the old .env exported (e.g. MCP_TOKEN_URL),
# so nothing from the old mode leaks into the new one.
FRESH_MAKE := env $(addprefix -u ,$(ENV_VARS)) $(MAKE) --no-print-directory
# make start: the mode asked for, else the current .env, else the default (keycloak).
START_FILE := $(if $(MODE),$(MODE_FILE_$(MODE)),$(if $(wildcard .env),.env,$(MODE_FILE_keycloak)))

# Supply-chain tools for `make sbom` / `make scan`, pinned by digest. Anchore's Syft and Grype
# rather than Trivy: Trivy's releases and images were compromised in March 2026
# (CVE-2026-33634); see docs/deep-dives/security.md.
# anchore/syft:v1.52.0-nonroot and anchore/grype:v0.119.0-nonroot
SYFT  ?= anchore/syft@sha256:8b1c0cdeaa859b4553a1f499ef30f5173f5b4deb0f6e7ce5849632c7ac4b9c1b
GRYPE ?= anchore/grype@sha256:946f9705680946f07250059edc4fbdc11c8e948055fe30c99e6f3e239d5e7ab3
# make scan fails on findings of this severity or worse (negligible|low|medium|high|critical)
SCAN_FAIL_ON ?= critical
# Secret scanning of the repository (`make secret-scan`; .pre-commit-config.yaml pins the same) and Dockerfile
# linting (`make check-config`). zricethezav/gitleaks:v8.30.1, hadolint/hadolint:v2.15.1
GITLEAKS ?= zricethezav/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
HADOLINT ?= hadolint/hadolint@sha256:32dac94127fd60b7b7e3fbfc65e1383b9b5e25c9bfd7b8536de7a539fe68a12d

# A bare `make` lists the targets; it never starts anything by surprise.
.DEFAULT_GOAL := help
help:          ## list the targets (what a bare `make` does)
	@grep -E '^[a-z-]+:.*## ' Makefile | sed 's/:[^#]*## /\t/' | awk -F'\t' '{printf "  %-15s %s\n", $$1, $$2}'

start:         ## everything, end to end: mode, services, models, data. make start [MODE=keycloak|plain] [GPU=true|false]
	$(CHECK_MODE)
	$(CHECK_GPU)
	@if [ -f .env ] && [ "$$(grep -v '^GPU=' $(START_FILE))" = "$$(grep -v '^GPU=' .env)" ]; then \
		echo "Mode unchanged: $$(grep ^COMPOSE_FILE .env)"; \
	else $(call SWITCH_TO,$(START_FILE)); fi
	@$(SET_GPU)
	@echo "make up pull-models ingest  (fresh make for the new mode)"
	@$(FRESH_MAKE) up pull-models ingest
	@echo 'Ready. Try: make run Q="Why did build-api fail?"   (lost? make doctor)'

doctor:        ## where am I? check setup in course order, print the next fix (changes nothing)
	@PYTHONPATH=src uv run python scripts/doctor.py

gpu-check:     ## with GPU=true: fail early if Docker has no NVIDIA runtime
	$(CHECK_GPU)
	@if [ "$(GPU)" = true ]; then docker info --format '{{json .Runtimes}}' | grep -q nvidia || { \
		echo "GPU=true, but Docker has no 'nvidia' runtime. Install the NVIDIA Container Toolkit and run"; \
		echo "'sudo nvidia-ctk runtime configure --runtime=docker', then restart Docker (docs/deep-dives/portability.md, \"GPU\"). Or GPU=false."; exit 1; }; fi

up: gpu-check $(NEEDS_SECRETS) ## build and start the services; wait until healthy (removes services the mode no longer has)
	@# secrets/.restart-needed means `make secrets` replaced a file that running services still hold
	@# (a renewed certificate, a rotated key): recreate the containers so they load the new one.
	@if [ -f secrets/.restart-needed ]; then \
		echo "Secrets changed: recreating the containers"; \
		$(COMPOSE) up -d --build --wait --remove-orphans --force-recreate && rm -f secrets/.restart-needed; \
	else $(COMPOSE) up -d --build --wait --remove-orphans; fi

down:          ## stop containers (volumes are kept)
	$(COMPOSE) down

mode:          ## switch security mode only: make mode MODE=keycloak|plain [GPU=true|false] (no MODE: show current)
ifeq ($(MODE),)
	@echo "Current: COMPOSE_FILE=$(COMPOSE_FILE)  GPU=$(GPU)"
	@echo "Switch with: make mode MODE=keycloak|plain  (docs/deep-dives/security.md, \"Which mode when\")"
else
	$(CHECK_MODE)
	$(CHECK_GPU)
	@$(call SWITCH_TO,$(MODE_FILE_$(MODE)))
	@$(SET_GPU)
	@echo "make up  (fresh make for the new mode)"
	@$(FRESH_MAKE) up
endif

pull-models:   ## download the models (one-off container, the only one with internet), then check models.lock
	$(COMPOSE) run --rm --build ollama-pull $(CHAT_MODEL) $(EMBED_MODEL)
	PYTHONPATH=src uv run python scripts/check_models.py

pin-models:    ## record the installed model digests in models.lock (after reviewing a new model)
	PYTHONPATH=src uv run python scripts/check_models.py --update

ingest:        ## chunk, embed and load data/corpus into the vector DB
	PYTHONPATH=src uv run python -m rag.ingest

mcp:           ## run the MCP server natively (instead of the container) on 127.0.0.1:8000
	PYTHONPATH=src uv run python -m mcp_server.server

# The three agents (docs/deep-dives/agents.md): AGENT=loop|graph|prebuilt, default loop. APPROVE=true (graph only)
# asks you before every tool call.
AGENTS := loop graph prebuilt
AGENT_NAME = $(or $(AGENT),loop)
CHECK_AGENT = $(if $(filter $(AGENT_NAME),$(AGENTS)),,$(error Unknown AGENT '$(AGENT)'. Use loop, graph or prebuilt))
CHECK_APPROVE = $(if $(filter true,$(APPROVE)),$(if $(filter graph,$(AGENT_NAME)),,$(error APPROVE=true needs AGENT=graph: only the graph agent has the approval step)))

run: $(NEEDS_SECRETS) ## ask one agent one question, natively: make run [AGENT=loop|graph|prebuilt] [APPROVE=true] Q="..."
	$(CHECK_AGENT)
	$(CHECK_APPROVE)
	PYTHONPATH=src uv run python -m agent.$(AGENT_NAME) $(if $(filter true,$(APPROVE)),--approve) $(Q)

run-container: $(NEEDS_SECRETS) ## same, but the agent runs in a container: make run-container AGENT=graph Q="..."
	$(CHECK_AGENT)
	$(COMPOSE) run --rm --build agent python -m agent.$(AGENT_NAME) $(Q)

eval: $(NEEDS_SECRETS) ## run the evals against one agent: make eval AGENT=loop|graph|prebuilt
	$(CHECK_AGENT)
	PYTHONPATH=src uv run python evals/run_evals.py $(AGENT_NAME)

clean:         ## stop containers AND delete volumes (models + vector data); keeps images and files (all of it: make reset)
	$(COMPOSE) down --volumes --remove-orphans

# make reset: everything this repo put on the machine, so the next `make start` is a newcomer's
# first run. Both modes and both profiles, so no service is missed. The base images come from
# the Dockerfiles' FROM and COPY --from lines; the scanners from the variables above. An image
# another project still uses is kept (docker refuses, and the error is ignored). Not touched:
# what Part 0 installed (Docker, uv, Python), and uv's download cache (`uv cache clean`).
BASE_IMAGES = $$(sed -n 's/^FROM \([^ ]*\).*/\1/p; s/^COPY --from=\([^ ]*\) .*/\1/p' src/*/Dockerfile* | sort -u)
reset:         ## back to a fresh clone: containers, volumes, images, .env, secrets/, .venv, reports, git hooks. Asks first (YES=1 skips)
	@echo "This deletes, for this repo only:"
	@echo "  - every container and volume (the models: about 2.3 GB to download again; the vector data)"
	@echo "  - every image it built or pulled, including base images and scanners"
	@echo "  - .env and .env.bak (your settings), secrets/ (keys, certificates), .venv, reports/, caches"
	@echo "  - the git hooks (make hooks turns them on again)"
	@echo "Your code and any changes to tracked files are kept."
	@[ "$(YES)" = 1 ] || { printf 'Type yes to continue: '; read answer; [ "$$answer" = yes ]; } \
		|| { echo "Cancelled, nothing deleted."; exit 1; }
	COMPOSE_FILE=compose.yaml:compose.secure.yaml $(COMPOSE) --profile tools --profile agent \
		down --volumes --remove-orphans --rmi all
	-docker image rm $(BASE_IMAGES) $(SYFT) $(GRYPE) $(GITLEAKS) $(HADOLINT) 2>&1 | grep -v "No such image"
	-[ -x .venv/bin/pre-commit ] && .venv/bin/pre-commit uninstall
	rm -rf .env .env.bak secrets .venv reports .cache .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	@echo "Done: this folder is like a fresh clone. Start again with docs/course/01-setup.md (uv sync, then make start)."

secrets:       ## secure mode: create what is missing in secrets/, renew certificates that expire within 30 days
	uv run python scripts/dev_secrets.py

secrets-status: ## show when each certificate expires (exit 1 if one needs renewal)
	uv run python scripts/dev_secrets.py --status

secrets-rotate: ## replace EVERY generated secret and certificate, then recreate the running containers
	uv run python scripts/dev_secrets.py --rotate
	@if [ -n "$$($(COMPOSE) ps -q)" ]; then $(MAKE) --no-print-directory up; \
	else echo "Stack is down: the next make up uses the new secrets."; fi

sbom:          ## build images and write a CycloneDX SBOM per image to reports/
	$(COMPOSE) --profile agent build
	@mkdir -p reports
	@for image in $$($(COMPOSE) --profile agent config --images | sort -u); do \
		name=$$(echo $$image | tr '/:@' '___' | cut -c1-80); \
		echo "SBOM $$image -> reports/$$name.cdx.json"; \
		docker image inspect $$image >/dev/null 2>&1 || docker pull -q $$image >/dev/null; \
		docker save $$image -o reports/$$name.tar || exit 1; \
		docker run --rm --user $$(id -u):$$(id -g) --network none -v $(CURDIR)/reports:/reports $(SYFT) \
			docker-archive:/reports/$$name.tar -q -o cyclonedx-json=/reports/$$name.cdx.json || exit 1; \
		rm -f reports/$$name.tar; \
	done

scan:          ## scan the SBOMs from `make sbom` for CVEs (fails on SCAN_FAIL_ON; exceptions: .grype.yaml)
	@mkdir -p .cache/grype
	@status=0; for sbom in reports/*.cdx.json; do \
		echo "== $$sbom"; \
		docker run --rm --user $$(id -u):$$(id -g) -e GRYPE_DB_CACHE_DIR=/cache \
			-v $(CURDIR)/.cache/grype:/cache -v $(CURDIR)/reports:/reports:ro \
			-v $(CURDIR)/.grype.yaml:/grype.yaml:ro $(GRYPE) -c /grype.yaml \
			sbom:/$$sbom --fail-on $(SCAN_FAIL_ON) || status=1; \
	done; exit $$status

secret-scan:   ## scan the whole git history for committed secrets (gitleaks, offline, read-only)
	docker run --rm --network none --user $$(id -u):$$(id -g) -e HOME=/tmp \
		-v $(CURDIR):/repo:ro $(GITLEAKS) git /repo --redact --no-banner

hooks:         ## once per clone: turn on the git hooks in .pre-commit-config.yaml (blocks commits adding a secret)
	@# An older version of this target set core.hooksPath, which pre-commit refuses to work with.
	@if [ "$$(git config --get core.hooksPath)" = ".githooks" ]; then git config --unset core.hooksPath; fi
	uv run pre-commit install
	@echo "Hooks on: every git commit now runs .pre-commit-config.yaml (skip once: git commit -n)"

lint:          ## lint and format check of all Python code (ruff, the version in uv.lock); fix with: uv run ruff check --fix . && uv run ruff format .
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .

check-config:  ## validate the compose config for every mode and GPU setting, and lint the Dockerfiles
	@for files in compose.yaml compose.yaml:compose.secure.yaml; do for runtime in runc nvidia; do \
		COMPOSE_FILE=$$files OLLAMA_RUNTIME=$$runtime $(COMPOSE) --profile agent --profile tools config -q \
			&& echo "ok  compose  $$files  runtime=$$runtime" || exit 1; done; done
	@for f in src/*/Dockerfile src/ollama/Dockerfile.proxy; do \
		docker run --rm --network none -i $(HADOLINT) hadolint - < $$f && echo "ok  hadolint $$f" || exit 1; done
