"""`make doctor`: where am I, and what is the next thing to do?

Checks the setup in the order the course builds it, and stops at the first problem with the
command that fixes it and the course part that explains it. Changes nothing; safe to run any
time, for example after a break or when something in the course does not work.

    make doctor          # make loads .env for you
"""

import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSE = "docs/course"
TROUBLESHOOTING = "docs/reference/troubleshooting.md"


def ok(text: str) -> None:
    print(f"  ok    {text}")


def stop(problem: str, fix: str, where: str) -> int:
    problem = " ".join(problem.split())  # error texts can span lines
    print(f"  FAIL  {problem}\n\n  Fix:  {fix}\n  Read: {where}\n  Still stuck: {TROUBLESHOOTING}")
    return 1


def _settings(env_file: Path) -> list[str]:
    """The variable names an .env example file sets."""
    return [
        line.split("=", 1)[0]
        for line in env_file.read_text().splitlines()
        if "=" in line and not line.lstrip().startswith("#")
    ]


def compose_services() -> dict[str, str]:
    """{service: state} for the running stack; state is the health if there is one."""
    result = subprocess.run(
        ["docker", "compose", "ps", "--format", "json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,  # a failure is reported below, with docker's own message
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "docker compose ps failed")
    out = result.stdout.strip()
    rows = (
        json.loads(out) if out.startswith("[") else [json.loads(l) for l in out.splitlines() if l]
    )
    return {r["Service"]: r.get("Health") or r.get("State", "") for r in rows}


def main() -> int:
    # Harmless, and the course already says so; here it would only hide the results.
    warnings.filterwarnings("ignore", message="Failed to obtain server version")
    print("make doctor: checking the setup in course order\n")

    # 1. Configuration (Part 1, setup)
    if not (ROOT / ".env").exists():
        return stop(
            "no .env: the stack was never started", "make start MODE=plain", f"{COURSE}/01-setup.md"
        )
    secure = "compose.secure.yaml" in os.environ.get("COMPOSE_FILE", "compose.secure.yaml")
    mode = "secure (Keycloak)" if secure else "plain"
    example = ROOT / (".env.example" if secure else ".env.plain.example")
    missing_vars = [v for v in _settings(example) if v not in os.environ]
    if missing_vars:
        again = "keycloak" if secure else "plain"
        return stop(
            f"your .env is older than {example.name}: it lacks {', '.join(missing_vars)}",
            f"make mode MODE={again}   (copies the current settings, keeps the old file "
            "as .env.bak)",
            TROUBLESHOOTING,
        )
    ok(f".env found, mode: {mode}, GPU={os.environ.get('GPU', 'false')}")

    # 2. Containers
    try:
        services = compose_services()
    except (OSError, RuntimeError) as error:
        return stop(
            f"cannot talk to Docker ({error})",
            "start Docker, then run make doctor again",
            f"{COURSE}/00-prerequisites.md",
        )
    wanted = ["ollama", "ollama-proxy", "vector-db", "mcp-server"] + (
        ["keycloak"] if secure else []
    )
    if not services:
        return stop("the stack is not running", "make up", f"{COURSE}/14-stop-and-come-back.md")
    bad = [
        f"{s} ({services.get(s, 'not running')})" for s in wanted if services.get(s) != "healthy"
    ]
    if bad:
        return stop(
            f"not healthy: {', '.join(bad)}",
            "make up   (check the mode with: make mode)",
            f"{COURSE}/01-setup.md",
        )
    ok(f"containers healthy: {', '.join(wanted)}")

    # Imported here: they need the settings from .env, checked above.
    sys.path.insert(0, str(ROOT / "src"))
    from ollama import Client
    from security import ollama_headers, tls_verify

    # 3. Models (Part 2). Only when the model API is this stack's Ollama: against vLLM or a
    # hosted API (Part 13) there is nothing to pull or pin, and step 3b checks the API itself.
    if not os.environ["LLM_BASE_URL"].startswith(os.environ.get("OLLAMA_BASE_URL", "-")):
        ok("model API is not this stack's Ollama: skipping the Ollama model check")
    else:
        try:
            client = Client(
                host=os.environ["OLLAMA_BASE_URL"], verify=tls_verify(), headers=ollama_headers()
            )
            installed = {m.model for m in client.list().models}
        except Exception as error:  # noqa: BLE001 - report any failure, the fix is the same
            return stop(
                f"cannot reach the model proxy ({type(error).__name__}: {error})",
                "make mode   (does .env match the running stack?), then make up",
                f"{COURSE}/02-language-model.md",
            )
        models = [
            m if ":" in m else f"{m}:latest"
            for m in (os.environ["CHAT_MODEL"], os.environ["EMBED_MODEL"])
        ]
        missing = [m for m in models if m not in installed]
        if missing:
            return stop(
                f"models not downloaded: {', '.join(missing)}",
                "make pull-models",
                f"{COURSE}/02-language-model.md",
            )
        ok(f"models downloaded: {', '.join(models)}")

    # 3b. The same models over the OpenAI-compatible API the agents use (Parts 2 and 13)
    import llm

    try:
        served = {m.id for m in llm.sync_client().models.list()}
    except Exception as error:  # noqa: BLE001
        return stop(
            f"the model API at {os.environ['LLM_BASE_URL']} refuses "
            f"({type(error).__name__}: {error})",
            "make mode   (does .env match the running stack?), then make up",
            f"{COURSE}/13-from-demo-to-real-work.md",
        )
    ok(f"model API answers at {os.environ['LLM_BASE_URL']} ({len(served)} models)")

    # 4. Runbooks in the vector database (Part 4)
    from rag import COLLECTION, qdrant

    try:
        db = qdrant()
        chunks = db.count(COLLECTION).count if db.collection_exists(COLLECTION) else 0
    except Exception as error:  # noqa: BLE001
        return stop(
            f"cannot reach Qdrant ({type(error).__name__})", "make up", f"{COURSE}/04-rag.md"
        )
    if not chunks:
        return stop("no runbooks in the vector database", "make ingest", f"{COURSE}/04-rag.md")
    ok(f"runbooks loaded: {chunks} chunks in '{COLLECTION}'")

    # 5. Tool server, with a token in secure mode (Parts 5 and 9)
    import asyncio

    from security import mcp_client

    async def list_tools() -> list[str]:
        async with mcp_client() as mcp:
            return [t.name for t in await mcp.list_tools()]

    try:
        tools = asyncio.run(list_tools())
    except Exception as error:  # noqa: BLE001
        where = f"{COURSE}/09-secure-mode.md" if secure else f"{COURSE}/05-mcp.md"
        return stop(
            f"cannot list the tools ({type(error).__name__}: {error})",
            "make mode   (does .env match the running stack?), then make up",
            where,
        )
    ok(f"tool server answers{' with a Keycloak token' if secure else ''}: {', '.join(tools)}")

    print("\nAll good. Pick up where you left off: the list of parts is in docs/course/README.md")
    print('Quick test: make run Q="Why did build-api fail?"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
