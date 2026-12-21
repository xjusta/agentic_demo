# Production next steps

> **Deep dive**, optional. Best read after [Part 13](../course/13-from-demo-to-real-work.md). [Back to the course](../course/README.md)

This repo is teaching material: one machine, small and readable. This page lists what a
production-grade version would need, so the gap is explicit.

**Status:** section 1 (security) is implemented, see [security.md](security.md); the rest is not built,
except the small items noted below. Treat it as a list of exercises and follow-ups: cloud and
Kubernetes deployment is deliberately out of scope for this repo.

This page is the analysis: everything a real deployment would need. What this repo will
actually build next, in order, is the [roadmap](../../ROADMAP.md).

## How close are we?
Close to production-shaped in packaging and the auth flow; far in data, quality and operations.
It is a solid teaching and pilot demo, not a deployable service.

| Area | Where we are |
|---|---|
| Config, packaging, images | Close: env-var config, digests, locked dependencies, pinned model weights, health checks |
| Container runtime | Close: no capabilities, `no-new-privileges`, resource limits, no internet at run time, log rotation, enforced by a test |
| Auth flow | Close: JWTs with per-tool scopes checked against an IdP's keys; a real IdP is a config change |
| Identity provider setup | Dev instance: Keycloak with no persistence or HA, dev secrets and CA, agent identity only (section 1) |
| Network | Partly: Ollama only behind its proxy (internal network, endpoint allowlist, a shared API key); no mutual TLS, no per-service segmentation for the rest |
| Data | Gap: `get_pipeline_status` is mocked |
| Answer quality | Gap: 8 evals tuned on themselves, 5/8 to 8/8 between runs, no held-out set or CI gate (CI gate planned: [roadmap](../../ROADMAP.md)) |
| Observability, reliability, delivery | Gap: no metrics/traces/audit, no retries, no registry or Kubernetes. A CI workflow runs the tests and scans |
| Model | Gap: a 3B model. `GPU=true` works on a desktop GPU (evals 47 s to 5 s); a bigger model and a real GPU host are still open (section 5) |

## Already production-minded
Pinned dependencies (`uv.lock`), image digests and model digests (`models.lock`); config only
through environment variables; no hardcoded hosts; hardened containers (non-root, read-only, no
capabilities, `no-new-privileges`, resource limits) with no internet at run time; ports bound to
`127.0.0.1`; health endpoints; one auth seam in the MCP server; telemetry and tracing off; log
redaction and rotation; secret scanning and config validation ([security.md](security.md), sections 2 and 5 to 7).

## Gaps, by area

### 1. Security and access (built, on by default, see [security.md](security.md))
Built and tested: MCP bearer-token auth (JWT) with per-tool scopes, TLS between all services,
a Qdrant API key, secrets as files via `make secrets` (a stand-in for a real store), input
validation on tool arguments, a prompt-injection tripwire at ingest, a read-only tool policy, and
`make sbom` / `make scan`. Built 2026-10-22, closing gaps listed here before: container
hardening with resource limits, no internet at run time (downloads in a one-off container),
pinned model weights, log redaction and retention, secret scanning (history and pre-commit),
config validation, and a CI workflow. Still open (details in [security.md](security.md)):
- A production identity provider. The local Keycloak is an IdP but runs as a dev instance: an
  embedded database on a tmpfs (nothing survives a restart, a disabled client comes back
  enabled), no high availability, random dev secrets, a throwaway CA, and a bootstrap admin
  password. Production: Postgres and an exported realm, or the company IdP (set `MCP_JWKS_URI`,
  `MCP_JWT_ISSUER`, `MCP_JWT_AUDIENCE`, `MCP_TOKEN_URL`; no code change). It also carries only
  the agent's identity, not the person who asked: user login and token exchange are not built.
- **Model weights are checked, not mirrored** (threat note: [security.md](security.md), section 5). `models.lock` pins each model's digest and
  `make pull-models` fails if the weights changed, but the pull still downloads from the public
  registry by tag. Production: a mirror you control, so a changed tag never reaches you.
- **Egress is all or nothing.** At run time no container has internet; `ollama-pull` has all of
  it. Production: an egress proxy or NetworkPolicy that allows only the model registry, and no
  download step at all where weights come from the mirror.
- **Container hardening, the rest:** the default seccomp and AppArmor profiles only (no custom
  profile), and no image signature check before running.
- A real secret store (vault or platform secrets) and PKI instead of files from `make secrets`.
  The script now renews certificates before they expire and can rotate everything
  (`make secrets-status`, `make secrets-rotate`, [security.md](security.md) section 4), but one script on one machine
  still holds the CA key, and nothing revokes a certificate. Next step if wanted: Vault or OpenBao
  with a PKI engine behind an agent sidecar that writes the same files (no service code change).
- **Ollama behind one shared key.** Built 2026-10-22: Ollama is on an internal network only its
  proxy joins, and the proxy requires a key (secure mode) and passes only the endpoints the repo
  uses ([security.md](security.md), section 6). Still missing: per-client credentials (every client sends the same
  key, which does not expire), and mutual TLS between the proxy and its clients.
- Accepted scan findings in the Ollama binary, Keycloak's Java, orjson and Debian's perl-base (`.grype.yaml`, review by 2027-03-16).
- **CI is not a required check.** `.github/workflows/ci.yml` runs the tests, `make check-config`,
  `make secret-scan` and `make sbom`/`make scan` on every push. Branch protection that requires
  it before merging is up to whoever runs a fork ([roadmap](../../ROADMAP.md), item 3).
- **The checks are not enforced on merge or push.** The pre-commit hook fires only on `git
  commit`, and only in a clone where `make hooks` was run (`pre-commit install` writes
  `.git/hooks/pre-commit`, which git never copies, so a fresh clone has none). A fast-forward
  merge creates no commit, so it runs no hook at all, and `git commit -n` skips it. Fix, small:
  a `make verify` target (tests, `make check-config`, `make secret-scan`) as a `pre-push` hook
  in `.pre-commit-config.yaml`, installed by `make hooks`; then CI as a required check with
  branch protection, which is the gate that does not depend on one machine.
- **The NVIDIA Container Toolkit is a root-trusted package source** (an apt repository, plus a
  hook in container start-up). Tested at 1.20.1. Pin the version you install, check NVIDIA's
  security advisories for it at install and at every upgrade, and compare the repository key
  fingerprint with NVIDIA's published one.

### 2. Reliability and evaluation
- **Answer quality is the weak point.** On `llama3.2:3b` the 8 evals scored 5 to 8 out of 8
  depending on the run, and the prompt was tuned on those same questions ([agents.md](agents.md)). Production
  needs a larger held-out eval set, several runs per question with a pass rate, and a CI gate
  that blocks a prompt, model or tool change that lowers it.
- **Retries, timeouts and fallbacks** for model and tool calls. A model-server restart currently
  fails the request.
- **Cost and rate limits:** token budgets and concurrency caps.

### 3. Observability
- Structured logs, metrics (latency, tool-call counts, errors) and traces across agent, MCP
  server, Qdrant and Ollama.
- Tracing is off here on purpose. In production use a self-hosted collector (for example
  OpenTelemetry) so data stays inside your boundary.
- Audit log of which tool was called, by whom, with which arguments.
- **Log content and retention (built for this machine).** Our Python processes redact tokens,
  keys and secret-file contents in every log record, and Docker keeps 3 x 10 MB per container
  ([security.md](security.md), section 7). Production: ship logs to a collector with access control, set retention
  there by policy, and apply the same redaction rules to the other services' logs.

### 4. State and data
- **Persistent checkpointer** (for example Postgres) instead of `InMemorySaver`, so paused
  approvals survive a restart. It needs its own service and volume.
- **Real data** behind `get_pipeline_status` (mocked today): a CI integration with scoped,
  read-only credentials.
- **Runbook ingestion:** versioning, re-indexing on change, per-document access control, and
  backups of Qdrant.

### 5. Deployment and operations
- Kubernetes manifests or Helm in `deploy/` (see [portability.md](portability.md)), autoscaling, GPU nodes, and a PVC for
  models.
- CI/CD: build, test, scan, sign, promote. Evals in CI and signed images in a registry are next
  on the [roadmap](../../ROADMAP.md) (items 1 and 4); promotion between environments is not.
- Qdrant high availability and backup instead of one container with one volume.
- A decision on model hosting (self-hosted Ollama or vLLM, or a managed API) with its
  data-residency and licensing consequences.
- **GPU switch (built and tested 2026-10-22):** `GPU=true|false` in `.env` or on the make command
  line, same in both security modes ([portability.md](portability.md), "GPU"). Tested on one machine (RTX 5070 Ti,
  WSL2, toolkit 1.20.1): the hardened container runs on the GPU unchanged and the 8 evals take
  about 5 s instead of 47 s. Not yet done: a bigger model, other GPUs, a cloud GPU node.
- **Moving to vLLM: the code part is done (2026-12-20).** Every model call goes through the
  OpenAI-compatible API in one module (`src/llm.py`), so the agents and RAG need only new values
  for `LLM_BASE_URL`, `LLM_API_KEY_FILE` and the model names. What is left is on the server
  side: run vLLM with tool calling switched on and the tool-call parser that matches the model
  (check vLLM's docs for the current flags), decide where the embeddings are served (moving them
  means re-running `make ingest`), and re-run the evals: tool calling is what differs most
  between models and servers.

### 6. Quality engineering
- Today there are 78 tests (3 for the agent loop, 14 for tools, RAG and the MCP server, 21 for security, 11 for Keycloak, 10 for the secret lifecycle, 14 for the Compose policy, 5 for the model client; 7 of the Keycloak ones need the service running). Add integration tests against the containers, contract tests for
  the tool signatures, and load tests.
- Type checking and dependency-update automation in CI. Linting and formatting are built:
  ruff (`make lint`), in the commit hook and in CI.
- Config validation is built: `make check-config` (`docker compose config` for both modes and
  both GPU settings, hadolint on every Dockerfile) and `tests/test_compose.py` (hardening,
  127.0.0.1 ports, no internet, pinned images, checked on the merged config). Both run in CI.

### 7. Packaging as a single artifact
A first run is one command: `make start [MODE=keycloak|plain]` (built 2026-10-22). It
picks the security mode, starts the services, pulls the models (about 2.3 GB the first time)
and runs the ingest. The steps stay separate targets underneath because models and vector data
are state in volumes, not code in an image. Further options, best first:
1. **One command without make (small change).** A one-shot `init` service in `compose.yaml` that
   waits for Ollama and Qdrant, pulls the models and runs the ingest, so a bare
   `docker compose up` starts the whole app from nothing (the artifact is `compose.yaml` plus
   `.env`). Useful once there is no repo checkout on the target machine.
2. **Versioned images in a registry.** Build the agent and MCP-server images, tag them per
   release, and push them to a registry (scanned and signed, see section 1). A colleague then
   needs only `compose.yaml` and `.env`, with no source code or build step. Planned:
   [roadmap](../../ROADMAP.md), item 4.
3. **Helm chart or Kubernetes manifests** for the same idea on a cluster (`deploy/` is the placeholder for
   them).
4. **Not recommended: everything in one container.** Ollama, Qdrant, the MCP server and the agent
   behind a process supervisor breaks the one-process-per-container rule (health checks,
   restarts and scaling per service), and baking models into the image makes it 3 GB or more and
   ties it to one model.

### 8. Next improvements to this demo (small, no new services)
Good first exercises. Each one makes the existing numbers more trustworthy without changing
the architecture.
1. **Held-out eval set.** Keep `evals/questions.jsonl` as the tuning set and add a second file
   the prompt is never tuned on. Add a retrieval-only check (did the right chunk come back?) so a
   failure can be traced to retrieval or to generation.
2. **Multi-run pass rate.** Let `evals/run_evals.py` run each question N times and report a pass
   rate per question and overall, instead of one number per run.
3. **Graph routing test.** Test `build_graph` with a fake chat model: tool call goes to `tools`,
   no tool call ends, and with approval on, a rejection returns to `model`. Needs no Ollama.
4. **Richer mock data.** Seed `get_pipeline_status` with a failure log or a flaky pipeline so the
   agent has something to reason about, not just a lookup.
5. **Small gaps.** Retry and timeout on model calls; ingest into a fresh collection and swap it
   in, so there is no window with no data.
6. ~~Close the Ollama gap~~: done 2026-10-22 (internal network, key and allowlist at the proxy).
7. ~~One chat-client factory~~: done 2026-12-20. Every model call goes through `src/llm.py`
   and the OpenAI-compatible API, so a vLLM switch is configuration (`LLM_BASE_URL`, a key,
   model names); no `LLM_BACKEND` variable is needed.
8. **Try a bigger model on the GPU** (`CHAT_MODEL`, with `OLLAMA_MEM_LIMIT` raised): the 16 GB
   card has room for a 4B to 8B model, and the evals show whether tool calling improves.

## Suggested order
1. Cheap and high value: multi-run evals with a held-out set (section 8, items 1 to 3).
2. A bigger model on the GPU (item 8; the chat-client factory, item 7, is done).
   Then, if the evals say a bigger model helps, vLLM as an opt-in profile.
3. Observability and a persistent checkpointer.
4. Real data behind `get_pipeline_status`, a production IdP and secret store, mTLS.
5. Kubernetes, CI/CD and signed images (evals in CI and signed images first: [roadmap](../../ROADMAP.md)).

Packaging (section 7, option 1: one command) is small and can be done at any point, even before
the items above.
