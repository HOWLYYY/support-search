"""Searches that are not part of the graded benchmark."""

from __future__ import annotations

from support_search.search import search

MODES = ("lexical", "semantic", "hybrid")


def search_report(es, vectors, encoder, queries: list[dict], size: int = 5) -> list[dict]:
    """Run the same search function as HTTP. No score cutoff and no abstention flag."""
    rows = []
    for query in queries:
        modes = {}
        for mode in MODES:
            hits = search(es, vectors, encoder, query["text"], mode, size)
            modes[mode] = [
                {
                    "ticket_id": hit["ticket_id"],
                    "title": hit["title"],
                    "score": hit["score"],
                    "ranks": hit["ranks"],
                }
                for hit in hits
            ]
        rows.append({"id": query["id"], "text": query["text"], "modes": modes})
    return rows
