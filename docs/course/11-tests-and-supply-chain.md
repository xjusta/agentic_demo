# Part 11: Tests, checks and supply chain

> **Part 11 of 14** · Stage 4: Make it safe · About 20 min, plus a few minutes of scanning · Before this: [Part 10](10-prompt-injection.md) · [All parts](README.md)

**Why:** an AI system is still software: it needs tests, linting and an inventory of what is in
its images.

**Do:** run these in order (secure mode stays on):
```
uv run pytest              # unit tests; with Keycloak up, its live tests run too
make check-config          # Compose files for every mode, Dockerfile lint
make secret-scan           # searches the whole git history for committed secrets
make hooks                 # once per clone: blocks commits that add a secret
make sbom                  # lists what is in each image (an SBOM) in reports/
make scan                  # checks those lists for known vulnerabilities (CVEs)
```

**You should see:** all pass. `make sbom` and `make scan` take a few minutes and need several GB
of disk. What each one checks: [reference: tests and checks](../reference/commands.md#tests-checks-and-supply-chain-scan).

**What happened:** CI (`.github/workflows/ci.yml`) runs the same commands on every push.
Accepted findings, each with a reason, are in `.grype.yaml`. The AI models are checked the same
way as the images: `models.lock` records the digest of each model, and `make pull-models` fails
if the weights behind a tag change. [Deep dive: security](../deep-dives/security.md), section 5, explains it.

> **At work:** Your platform's normal pipeline applies to an AI system too: the same SBOMs, scans and
> secret checks. Two things are new: models are dependencies (pinned, scanned, licence checked),
> and prompts are code (reviewed, versioned, and gated by evals).

---

**Next:** [Part 12: Optional: GPU and other models](12-gpu-and-other-models.md) → · ← [Part 10](10-prompt-injection.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [security, sections 5 to 7](../deep-dives/security.md).
