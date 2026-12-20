"""Check the downloaded models against models.lock, the way uv.lock pins Python packages.

    uv run python scripts/check_models.py           # `make pull-models` runs this after the pull
    uv run python scripts/check_models.py --update  # `make pin-models`: record what is installed

A model tag such as `llama3.2:3b` can point to new weights at any time. Its manifest digest
cannot: it is the sha256 of the manifest, which lists the sha256 of every weight file, and
`ollama pull` checks each file against it. Pinning that one digest pins the weights.

What this does not do: stop a changed tag from being downloaded. The pull fetches whatever the
tag points to; this check then fails, before anything uses the new weights unnoticed. To block
the download itself, pull from a mirror you control (docs/deep-dives/production-gaps.md, section 1).
"""

import argparse
import os
import sys
from pathlib import Path

from ollama import Client

from security import ollama_headers, tls_verify

LOCK = Path(__file__).resolve().parents[1] / "models.lock"


def full_name(model: str) -> str:
    """Ollama lists `nomic-embed-text` as `nomic-embed-text:latest`."""
    return model if ":" in model else f"{model}:latest"


def read_lock() -> dict[str, str]:
    pins = {}
    if LOCK.exists():
        for line in LOCK.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                name, digest = line.split()
                pins[name] = digest
    return pins


def write_lock(pins: dict[str, str]) -> None:
    header = (
        "# Pinned model manifests (sha256). Checked by `make pull-models`;\n"
        "# change only on purpose, with `make pin-models` (docs/deep-dives/security.md, section 5).\n"
    )
    LOCK.write_text(header + "".join(f"{n} {d}\n" for n, d in sorted(pins.items())))


def main(update: bool) -> int:
    wanted = [full_name(os.environ["CHAT_MODEL"]), full_name(os.environ["EMBED_MODEL"])]
    client = Client(
        host=os.environ["OLLAMA_BASE_URL"], verify=tls_verify(), headers=ollama_headers()
    )
    installed = {m.model: m.digest for m in client.list().models}
    pins = read_lock()

    missing = [m for m in wanted if m not in installed]
    if missing:
        print(f"Not downloaded: {', '.join(missing)}. Run `make pull-models`.")
        return 1
    if update:
        pins.update({m: installed[m] for m in wanted})
        write_lock(pins)
        print(f"Pinned in {LOCK.name}: " + ", ".join(f"{m} {installed[m][:12]}" for m in wanted))
        return 0

    failed = False
    for m in wanted:
        if m not in pins:
            print(f"NOT PINNED  {m} {installed[m][:12]}: review it, then `make pin-models`")
            failed = True
        elif pins[m] != installed[m]:
            print(
                f"CHANGED     {m}: pinned {pins[m][:12]}, installed {installed[m][:12]}. The tag "
                "now points to other weights. Review, then `make pin-models`, or restore them."
            )
            failed = True
        else:
            print(f"ok          {m} {installed[m][:12]}")
    return 1 if failed else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--update", action="store_true", help="pin the installed digests")
    sys.exit(main(parser.parse_args().update))
