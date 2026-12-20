"""Tool 2: search_runbooks. Semantic search over the markdown runbooks in data/corpus/."""

from collections.abc import Callable
from typing import TypedDict


class RunbookHit(TypedDict):
    title: str
    source: str  # file name of the runbook
    snippet: str  # the matching chunk of text
    score: float  # similarity, higher is better


Retriever = Callable[[str, int], list[RunbookHit]]

MAX_QUERY_CHARS = 500  # a question or an error line; anything longer is cut, not embedded whole


def search_runbooks(
    query: str, top_k: int = 3, retriever: Retriever | None = None
) -> list[RunbookHit]:
    """Find the runbook passages most relevant to a question or error message.

    `retriever` is the function that does the actual vector search. Production code leaves it
    as None and gets the real one from src/rag (built in step 3); unit tests pass a stub, so
    this tool can be tested without Ollama or Qdrant running.
    """
    query = query.strip()[:MAX_QUERY_CHARS]
    if not query:
        return []
    top_k = max(1, min(top_k, 10))  # the model chooses top_k, so clamp it to something sane
    if retriever is None:
        from rag.retrieve import retrieve  # imported lazily: rag depends on running services

        retriever = retrieve
    return retriever(query, top_k)
