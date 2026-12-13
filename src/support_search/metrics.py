"""Ranking metrics. gain(grade) = 2**grade - 1. Discount is log2(rank + 1)."""

from __future__ import annotations

import math

RELEVANT_AT = 2  # grades 2 and 3 count for Recall and MRR


def gain(grade: int) -> float:
    return float(2**grade - 1)


def dcg(grades: list[int]) -> float:
    total = 0.0
    for index, grade in enumerate(grades, start=1):
        total += gain(grade) / math.log2(index + 1)
    return total


def ndcg_at(ranked_ids: list[str], judgments: dict[str, int], cutoff: int = 10) -> float:
    """Unjudged documents contribute gain 0. Missing tail positions contribute 0."""
    grades = [judgments.get(ticket_id, 0) for ticket_id in ranked_ids[:cutoff]]
    ideal = sorted(judgments.values(), reverse=True)[:cutoff]
    ideal_dcg = dcg(ideal)
    if ideal_dcg == 0.0:
        return 0.0
    return dcg(grades) / ideal_dcg


def recall_at(ranked_ids: list[str], judgments: dict[str, int], cutoff: int = 5) -> float:
    relevant = {ticket_id for ticket_id, grade in judgments.items() if grade >= RELEVANT_AT}
    if not relevant:
        return 0.0
    found = [ticket_id for ticket_id in ranked_ids[:cutoff] if ticket_id in relevant]
    return len(set(found)) / len(relevant)


def mrr_at(ranked_ids: list[str], judgments: dict[str, int], cutoff: int = 10) -> float:
    for index, ticket_id in enumerate(ranked_ids[:cutoff], start=1):
        if judgments.get(ticket_id, 0) >= RELEVANT_AT:
            return 1.0 / index
    return 0.0


def mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)
