import pytest

from support_search.rrf import fuse
from support_search.search import snippet


def test_fusion_sums_reciprocal_ranks_and_breaks_ties_by_id():
    fused = fuse({"lexical": ["b", "a"], "semantic": ["a", "c"]}, k=60)
    scores = {row["ticket_id"]: row["score"] for row in fused}
    assert scores["a"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["b"] == pytest.approx(1 / 61)
    assert scores["c"] == pytest.approx(1 / 62)
    assert [row["ticket_id"] for row in fused] == ["a", "b", "c"]
    assert fused[0]["ranks"] == {"lexical": 2, "semantic": 1}


def test_empty_lexical_branch_still_returns_semantic_hits():
    fused = fuse({"lexical": [], "semantic": ["only-semantic"]}, k=60)
    assert fused[0]["ticket_id"] == "only-semantic"
    assert fused[0]["ranks"] == {"semantic": 1}
    assert fused[0]["score"] == 1 / 61


def test_duplicate_ids_inside_one_branch_count_once():
    fused = fuse({"lexical": ["a", "a"], "semantic": []}, k=60)
    assert len(fused) == 1
    assert fused[0]["ranks"]["lexical"] == 1


def test_equal_scores_sort_by_ticket_id():
    fused = fuse({"lexical": ["m", "a"], "semantic": ["a", "m"]}, k=60)
    assert [row["ticket_id"] for row in fused] == ["a", "m"]


def test_snippet_prefers_the_matching_token():
    body = "intro " * 40 + "the machine-readable line is missing " + "end " * 20
    text = snippet(body, "DOC-4412 machine-readable", limit=80)
    assert "machine-readable" in text
    assert text.startswith("…") or text.startswith("the")
