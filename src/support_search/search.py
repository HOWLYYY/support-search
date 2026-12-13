"""One search function for HTTP and for the benchmark."""

from __future__ import annotations

from support_search.rrf import fuse
from support_search.settings import params


def snippet(body: str, query: str, limit: int = 240) -> str:
    text = " ".join(body.split())
    if len(text) <= limit:
        return text
    folded = text.lower()
    at = -1
    for token in query.lower().split():
        if len(token) < 3:
            continue
        found = folded.find(token)
        if found >= 0:
            at = found
            break
    if at < 0:
        cut = text[:limit].rsplit(" ", 1)[0]
        return cut + "…"
    start = max(0, at - 60)
    piece = text[start:start + limit]
    if start > 0:
        piece = "…" + piece.split(" ", 1)[-1]
    if start + limit < len(text):
        piece = piece.rsplit(" ", 1)[0] + "…"
    return piece


def lexical_hits(es, query: str, limit: int | None = None) -> list[dict]:
    chosen = params()
    response = es.search(
        index="tickets",
        size=chosen["candidates"] if limit is None else limit,
        query={
            "multi_match": {
                "query": query,
                "fields": [f"title^{chosen['title_boost']}", "body"],
                "type": "best_fields",
            }
        },
    )
    hits = []
    for hit in response["hits"]["hits"]:
        source = hit["_source"]
        hits.append({
            "ticket_id": source["ticket_id"],
            "title": source["title"],
            "body": source["body"],
            "resolution": source["resolution"],
            "score": float(hit["_score"]),
        })
    return hits


def semantic_hits(qdrant, vector: list[float], limit: int | None = None) -> list[dict]:
    if limit is None:
        limit = params()["candidates"]
    found = qdrant.search(collection_name="tickets", query_vector=vector, limit=limit)
    hits = []
    for hit in found:
        payload = hit.payload
        hits.append({
            "ticket_id": payload["ticket_id"],
            "title": payload["title"],
            "body": payload["body"],
            "resolution": payload["resolution"],
            "score": float(hit.score),
        })
    return hits


def search(es, qdrant, encoder, query: str, mode: str, size: int, k: int | None = None) -> list[dict]:
    if k is None:
        k = params()["rrf_k"]
    lexical: list[dict] = []
    semantic: list[dict] = []
    if mode in ("lexical", "hybrid"):
        lexical = lexical_hits(es, query)
    if mode in ("semantic", "hybrid"):
        vector = encoder.encode([query])[0]
        semantic = semantic_hits(qdrant, vector)
    by_id = {}
    for hit in lexical + semantic:
        by_id.setdefault(hit["ticket_id"], hit)
    if mode == "hybrid":
        fused = fuse(
            {
                "lexical": [hit["ticket_id"] for hit in lexical],
                "semantic": [hit["ticket_id"] for hit in semantic],
            },
            k=k,
        )
        return [_view(by_id[row["ticket_id"]], query, row["score"], row["ranks"]) for row in fused[:size]]
    branch = lexical if mode == "lexical" else semantic
    return [
        _view(hit, query, hit["score"], {mode: rank})
        for rank, hit in enumerate(branch[:size], start=1)
    ]


def _view(hit: dict, query: str, score: float, ranks: dict) -> dict:
    return {
        "ticket_id": hit["ticket_id"],
        "title": hit["title"],
        "snippet": snippet(hit["body"], query),
        "resolution": hit["resolution"],
        "score": round(float(score), 6),
        "ranks": ranks,
    }


def document_for(ticket: dict, corpus_sha: str, model_revision: str) -> dict:
    return {
        "ticket_id": ticket["id"],
        "category": ticket["category"],
        "title": ticket["title"],
        "body": ticket["body"],
        "resolution": ticket["resolution"],
        "corpus_sha256": corpus_sha,
        "model_revision": model_revision,
    }
