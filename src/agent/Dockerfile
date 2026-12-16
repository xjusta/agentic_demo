# Build context is the repo root (compose.yaml sets it), so this can read pyproject.toml/uv.lock.
# python:3.12-slim-trixie (Debian 13; bookworm has Critical CVEs Debian will not fix, see docs/01)
FROM python:3.12-slim-trixie@sha256:cb33f7f771ecec2ef1225cf39b159591a040391bd73e4c01f00fdfc4c47611d2
# uv:0.11.26 - copied in as a single binary
COPY --from=ghcr.io/astral-sh/uv:0.11.26@sha256:3d868e555f8f1dbc324afa005066cd11e1053fc4743b9808ca8025283e65efa5 /uv /usr/local/bin/uv

# Dependencies come only from the committed uv.lock (--frozen = never re-resolve).
# The venv lives outside /app so the app directory can stay read-only.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY evals ./evals
# Non-root. A numeric uid works without creating a user in the image.
USER 10001:10001
CMD ["python", "-m", "agent.loop", "Why did the build-api pipeline fail?"]
