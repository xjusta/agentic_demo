# Part 11: Tests, checks and supply chain

> **Part 11 of 14** · Stage 4: Make it safe · About 20 min, plus a few minutes of scanning · Before this: [Part 10](10-prompt-injection.md) · [All parts](README.md)

**Why:** an AI system is still software: it needs tests, linting and an inventory of what is in
its images.

**Do:** run these in order (secure mode stays on):
```
uv run pytest              # unit tests; with Keycloak up, its live tests run too
make lint                  # Python style: lint and format check (ruff)
make check-config          # Compose files for every mode, Dockerfile lint
make secret-scan           # searches the whole git history for committed secrets
make hooks                 # once per clone: turns on the git hooks (blocks commits that add a secret)
make sbom                  # lists what is in each image (an SBOM) in reports/
make scan                  # checks those lists for known vulnerabilities (CVEs)
```

**You should see:** all pass, and `make hooks` prints `pre-commit installed at
.git/hooks/pre-commit`. `make sbom` and `make scan` take a few minutes and need several GB of
disk. What each one checks: [reference: tests and checks](../reference/commands.md#tests-checks-and-supply-chain-scan).

**Try it:** make a fake key and try to commit it:
```
uv run python -c "import secrets; print('github_token = ghp_' + secrets.token_hex(18))" > leak.txt
git add leak.txt
git commit -m "try the hook"     # refused: gitleaks prints the file, line and rule, secret hidden
git restore --staged leak.txt && rm leak.txt
```

**What happened:** `make hooks` ran `pre-commit install`. From now on every `git commit` in this
clone first runs the checks listed in `.pre-commit-config.yaml`: here gitleaks, on what you
staged, and ruff, which tidies the Python you changed (if it changed something, look, `git add`
and commit again). A false positive (a fake value in a test) gets a `gitleaks:allow` comment on that line,
with a reason; `git commit -n` skips the hooks, only as a last resort. CI
(`.github/workflows/ci.yml`) runs the same commands on every pull request and every push to `main`, so a skipped hook is
caught there.
Accepted findings, each with a reason, are in `.grype.yaml`. The AI models are checked the same
way as the images: `models.lock` records the digest of each model, and `make pull-models` fails
if the weights behind a tag change. [Deep dive: security](../deep-dives/security.md), section 5, explains it.

> **At work:** Most repos keep their git hooks in a `.pre-commit-config.yaml` at the root, like this
> one: after cloning, run `pre-commit install` once (here `make hooks`). Your platform's normal
> pipeline applies to an AI system too: the same SBOMs, scans and secret checks. Two things are new: models are dependencies (pinned, scanned, licence checked),
> and prompts are code (reviewed, versioned, and gated by evals).

---

**Next:** [Part 12: Optional: GPU and other models](12-gpu-and-other-models.md) → · ← [Part 10](10-prompt-injection.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [security, sections 5 to 7](../deep-dives/security.md); what each tool here is, and what you may use at work instead: [tech stack](../reference/tech-stack.md#checks-and-supply-chain).
