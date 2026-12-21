# Roadmap: coming next

What this repo will build next, in order. Planned, not built: each item says its status.

Not the same as [production gaps](docs/deep-dives/production-gaps.md): that page is the
analysis (everything a real deployment would need, most of it out of scope here). This page is
the intent: the few items this repo will actually take on, and why.

The theme of this round: **a real pipeline.** Today CI (`.github/workflows/ci.yml`) runs the
tests, the config checks and the secret scan, and builds and scans every image, on every pull request that changes what the images are built from.
But the images are thrown away with the CI machine, the scan reports too, a failing run does not
stop a merge, and nothing checks that a prompt change keeps the agent's answers good. At work,
a pipeline ends with a tested, scanned, signed image in a registry; this round gets there.

## 1. Evals in CI

**Status:** not started.

**Why:** prompts are code ([Part 7](docs/course/07-evals.md),
[Part 11](docs/course/11-tests-and-supply-chain.md)), but nothing enforces it: a prompt change
that breaks answers passes CI today. This is the one gate that is specific to AI systems.

**What:** a CI job that starts Ollama and Qdrant, pulls `llama3.2:3b`, ingests and runs
`make eval` for each agent. It runs on pull requests that touch `src/agent/`, `src/rag/`,
`src/tools/`, `evals/` or the models, and nightly. Answers vary between runs, so it passes on a
minimum score (for example 6 of 8), not 8 of 8: `evals/run_evals.py` gets a threshold option
(today it fails on anything below 8 of 8). CPU runner: slow (minutes per agent) but workable.

## 2. Keep each run's SBOMs and scan results

**Status:** not started.

**Why:** today the reports vanish with the CI machine. Keeping them answers "what was in the
image we built on that date?", which is what an audit or an incident asks.

**What:** an `actions/upload-artifact` step in the supply-chain job (pinned by commit SHA, like
the checkout step), saving `reports/` and the scan output for each run.

## 3. CI as a required check

**Status:** not started. A GitHub setting, not code.

**Why:** a red CI run can still be merged. Branch protection is the gate that does not depend on
anyone's laptop (the pre-commit hook does).

**What:** in the repository settings, protect `main`: require a pull request, and require the
`checks` and `supply-chain` jobs to pass. The course gets a short note on how to turn it on.

## 4. Publish signed images to GitHub's registry

**Status:** not started.

**Why:** build once, run the same image everywhere. Today every laptop and every CI run builds
its own copy, so the image that was scanned is not the image anyone runs. A registry plus a
signature lets anyone check what they pull came from this repo's pipeline.

**What:** on merge to `main`, a workflow:
1. builds the images and scans them (a failed scan pushes nothing);
2. pushes them to `ghcr.io/xjusta/agentic_demo/<service>`, tagged with the commit;
3. signs each image with cosign, keyless, using the workflow's GitHub identity (no keys to keep);
4. attaches each image's SBOM and a record of how it was built (build provenance).

Scope and costs:
- Our own images only: the agent, the MCP server, the Ollama proxy and Keycloak (about 1.7 GB).
  Not Ollama: it is the upstream image with small changes, and it rebuilds in a minute.
- Private images are fine: ghcr.io storage and bandwidth are "currently free" on every plan, with
  at least one month's notice before that changes (GitHub's billing docs, checked 2026-12-20).
- `make start` keeps building from source, because the Dockerfiles are part of the course. An
  optional `make pull-images` uses the published images instead.

## 5. Docs, when the items above are built

- [Part 11](docs/course/11-tests-and-supply-chain.md): where the images go, and how to check a
  signature (`cosign verify`).
- [Part 13](docs/course/13-from-demo-to-real-work.md): the registry at work (Artifactory,
  Harbor, Amazon ECR, Azure ACR) and the same build, scan, sign, push flow.
- [Tech stack](docs/reference/tech-stack.md): GitHub Container Registry and cosign.
- [Production gaps](docs/deep-dives/production-gaps.md): remove what this round closes.

## Later

[Production gaps, suggested order](docs/deep-dives/production-gaps.md#suggested-order) lists
what could follow: multi-run evals with a held-out set, observability, a persistent
checkpointer, real data behind the tools, Kubernetes.
