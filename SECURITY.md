# Security policy

This repository is teaching material: it runs on one machine, and its secrets are generated
locally by `make secrets` (never committed). It is not a hosted service. Even so, a weakness in
its code, its container setup or its course instructions matters, because people copy what
they learn.

## Reporting a vulnerability

Please report it privately, not in a public issue: on GitHub, open the **Security** tab of this
repository and choose **Report a vulnerability**. Include what you found, how to reproduce it,
and what an attacker could do with it.

You can expect a first answer within a week. Fixes go to `main`; there are no older releases
to patch.

## In scope

- the code in `src/`, `scripts/`, `evals/` and the `Makefile`;
- the Compose files, Dockerfiles and proxy configuration;
- course instructions that would lead someone to an unsafe setup.

## Already known

Accepted scan findings, each with its reason, are in `.grype.yaml`. Known limits of this demo
(for example a shared proxy key, no mutual TLS) are listed in
[docs/deep-dives/security.md](docs/deep-dives/security.md), section 8, and in
[docs/deep-dives/production-gaps.md](docs/deep-dives/production-gaps.md). Reports about those
are welcome only if they show a way in that the pages do not mention.
