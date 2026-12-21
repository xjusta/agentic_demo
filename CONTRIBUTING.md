# Contributing

Thanks for helping improve the course. Fixes to wording, steps that did not work for you, and
code changes are all welcome.

## Set up

Follow the course: [Part 0](docs/course/00-prerequisites.md) installs the tools and
[Part 1](docs/course/01-setup.md) starts the stack. Then turn on the git hooks, once per clone:

```
make hooks     # before each commit: a secret scan (gitleaks) and the Python linter (ruff)
```

## Before you open a pull request

```
uv run pytest          # the tests
make lint              # Python lint and format check
make check-config      # Compose files and Dockerfiles
```

CI runs these too, plus the secret scan and the image scan, on every pull request. The image scan is skipped
when the PR changes nothing the images are built or scanned from, such as a docs-only PR.

## Rules of this repo

- **Docs change with the code, in the same pull request.** If you rename a file, a `make`
  target, a setting or a command, search the repo for it and update every page that mentions
  it: the course, the deep dives, the reference, the README.
- **Each fact lives in one place.** Commands, switches and defaults are described in
  [docs/reference/commands.md](docs/reference/commands.md); the course links there.
- **A course step says what you should see.** If you change a step, run it and update its
  "You should see".
- **Pin what you add:** Python packages in `uv.lock`, images by digest, tools by version.
- **Never commit a secret.** Generated secrets live in `secrets/`, which git ignores.

## Pull requests

Open them against `main`. A code owner (see `.github/CODEOWNERS`) reviews, and CI must pass.
What is planned next is in [ROADMAP.md](ROADMAP.md): say there if you want to take an item.
