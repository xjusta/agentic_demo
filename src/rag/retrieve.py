"""Retrieve: embed a question, ask Qdrant for the nearest chunks. This is what the
`search_runbooks` tool calls."""

from rag import COLLECTION, QUERY_PREFIX, embed, qdrant


def retrieve(query: str, top_k: int) -> list[dict]:
    """Return the top_k chunks most similar to the query, as {title, source, snippet, score}."""
    [vector] = embed([query], QUERY_PREFIX)
    result = qdrant().query_points(COLLECTION, query=vector, limit=top_k, with_payload=True)
    return [
        {
            "title": p.payload["title"],
            "source": p.payload["source"],
            "snippet": p.payload["text"],
            "score": round(p.score, 4),
        }
        for p in result.points
    ]
