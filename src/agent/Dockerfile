# Build context is the repo root (compose.yaml sets it), so this can read pyproject.toml/uv.lock.
# python:3.14-slim-trixie (Debian 13; bookworm has Critical CVEs Debian will not fix, see docs/deep-dives/security.md)
FROM python:3.14-slim-trixie@sha256:03d49e06b761277805c529646a538515c22d7b1e2240fc62b704b0e027a2ae2e
# uv:0.13.16 - copied in as a single binary
COPY --from=ghcr.io/astral-sh/uv:0.13.16@sha256:492bbd8e3e2c99944a4c1d7b27710e89394d969552b744997797029223094c09 /uv /usr/local/bin/uv

# Dependencies come only from the committed uv.lock (--frozen = never re-resolve).
# The venv lives outside /app so the app directory can stay read-only.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# .python-version pins the exact Python (same as local runs and CI). Downloads are off, so a
# base image with any other version fails here instead of drifting.
COPY pyproject.toml uv.lock .python-version ./
# --no-cache: otherwise uv leaves its download cache (about 200 MB, a second copy of every
# package) in /root/.cache/uv, which makes the image bigger and the CVE scan report packages twice.
RUN uv sync --frozen --no-dev --no-install-project --no-cache

COPY src ./src
COPY evals ./evals
# Non-root. A numeric uid works without creating a user in the image.
USER 10001:10001
CMD ["python", "-m", "agent.loop", "Why did the build-api pipeline fail?"]
