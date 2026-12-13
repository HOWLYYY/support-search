"""Reciprocal rank fusion. Ranks start at 1. Ties break by ticket id."""

from __future__ import annotations

from support_search.settings import RRF_K


def fuse(branches: dict[str, list[str]], k: int = RRF_K) -> list[dict]:
    scores: dict[str, float] = {}
    ranks: dict[str, dict[str, int]] = {}
    for name, ids in branches.items():
        seen: set[str] = set()
        for rank, ticket_id in enumerate(ids, start=1):
            if ticket_id in seen:
                continue
            seen.add(ticket_id)
            scores[ticket_id] = scores.get(ticket_id, 0.0) + 1.0 / (k + rank)
            ranks.setdefault(ticket_id, {})[name] = rank
    ordered = sorted(scores, key=lambda ticket_id: (-scores[ticket_id], ticket_id))
    return [
        {"ticket_id": ticket_id, "score": scores[ticket_id], "ranks": dict(ranks[ticket_id])}
        for ticket_id in ordered
    ]
