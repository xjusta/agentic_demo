"""Ingest: read data/corpus/*.md -> chunk -> embed -> upsert into Qdrant.

Run with `make ingest`. Safe to run again: it rebuilds the collection from scratch, so the
corpus on disk is always the single source of truth.
"""

import logging
import os
import uuid
from pathlib import Path

from qdrant_client.models import Distance, PointStruct, VectorParams

from rag import COLLECTION, DOC_PREFIX, embed, qdrant
from rag.guard import injection_marker

log = logging.getLogger("rag.ingest")


def chunk_markdown(text: str) -> list[tuple[str, str]]:
    """Split a runbook into (title, chunk) pairs, one chunk per `## ` section.

    Runbook sections are short and self-contained, so splitting on headings keeps each chunk
    meaningful. The runbook title and section name are put in front of every chunk, because
    "Fix: rerun the stage" means nothing without knowing which runbook it belongs to.
    """
    lines = text.splitlines()
    title = next((l[2:].strip() for l in lines if l.startswith("# ")), "Untitled")
    chunks, heading, body = [], "", []

    def flush() -> None:
        content = "\n".join(body).strip()
        if content:
            chunks.append(
                (title, f"{title} / {heading}\n{content}" if heading else f"{title}\n{content}")
            )

    for line in lines:
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            flush()
            heading, body = line[3:].strip(), []
        else:
            body.append(line)
    flush()
    return chunks


def main() -> None:
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    corpus = Path(os.environ.get("CORPUS_DIR", "data/corpus"))

    records = []  # (source file, title, chunk text)
    for path in sorted(corpus.glob("*.md")):
        for title, chunk in chunk_markdown(path.read_text(encoding="utf-8")):
            # Runbook text ends up in the model's context, so a planted "ignore your instructions"
            # is a prompt injection. Quarantine (skip and log) such chunks instead of indexing them.
            if marker := injection_marker(chunk):
                log.warning(
                    "Quarantined a chunk of %s: looks like a prompt injection (%r)",
                    path.name,
                    marker,
                )
                continue
            records.append((path.name, title, chunk))
    if not records:
        raise SystemExit(f"Nothing to ingest: no markdown files in {corpus}, or all quarantined")

    vectors = embed([chunk for _, _, chunk in records], DOC_PREFIX)

    qdrant_client = qdrant()
    if qdrant_client.collection_exists(COLLECTION):
        qdrant_client.delete_collection(COLLECTION)
    qdrant_client.create_collection(
        COLLECTION, vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE)
    )
    qdrant_client.upsert(
        COLLECTION,
        points=[
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source}#{i}")),  # stable id per chunk
                vector=vector,
                payload={"title": title, "source": source, "text": chunk},
            )
            for i, ((source, title, chunk), vector) in enumerate(zip(records, vectors))
        ],
    )
    log.info(
        "Ingested %d chunks from %d files into '%s'",
        len(records),
        len({r[0] for r in records}),
        COLLECTION,
    )


if __name__ == "__main__":
    main()
