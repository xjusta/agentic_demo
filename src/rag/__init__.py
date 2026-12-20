"""RAG: ingest the runbooks into Qdrant (ingest.py) and search them (retrieve.py).

This file holds what both halves share: configuration from environment variables and the
embedding call. Services are found only through env vars (12-factor), so moving the model
server or Qdrant to another host is a config change, not a code change.
"""

import os

from qdrant_client import QdrantClient

import llm
from security import read_secret, tls_verify

COLLECTION = "runbooks"


def env(name: str) -> str:
    """Read a required setting. No defaults on purpose: a hostname baked into code is exactly
    what breaks the move to another host or Kubernetes. Copy .env.example to .env."""
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing environment variable {name}. Copy .env.example to .env.")
    return value


# nomic-embed-text was trained with a task prefix. Documents and questions get different
# prefixes so a question lands close to the passages that answer it.
DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


def embed(texts: list[str], prefix: str) -> list[list[float]]:
    """Turn texts into vectors with the embedding model, over the OpenAI-compatible API
    (`/v1/embeddings`, the same server as the chat model; src/llm.py)."""
    response = llm.sync_client().embeddings.create(model=env("EMBED_MODEL"),
                                                   input=[prefix + t for t in texts])
    return [item.embedding for item in response.data]


def qdrant() -> QdrantClient:
    """Connect to Qdrant. In secure mode the URL is https and an API key is required."""
    return QdrantClient(url=env("VECTOR_DB_URL"), api_key=read_secret("QDRANT_API_KEY_FILE"),
                        verify=tls_verify())
