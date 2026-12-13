import math

from support_search.metrics import dcg, gain, mrr_at, ndcg_at, recall_at


def test_ndcg_matches_a_hand_computed_example():
    # Returned order is irrelevant, then perfect. Ideal is perfect, then irrelevant.
    # gain(3) = 7, gain(0) = 0.
    ranked = ["bad", "good"]
    judgments = {"good": 3, "bad": 0}
    assert gain(3) == 7
    assert gain(0) == 0
    expected_dcg = 0 / math.log2(2) + 7 / math.log2(3)
    expected_idcg = 7 / math.log2(2) + 0 / math.log2(3)
    assert dcg([0, 3]) == expected_dcg
    assert ndcg_at(ranked, judgments, cutoff=10) == expected_dcg / expected_idcg


def test_perfect_order_is_one():
    assert ndcg_at(["good", "bad"], {"good": 3, "bad": 0}, cutoff=10) == 1.0


def test_unjudged_documents_add_no_gain_and_missing_tail_is_zero():
    # Only one judged relevant document, and it is missing from the ranking.
    assert ndcg_at(["other"], {"good": 2}, cutoff=10) == 0.0


def test_recall_and_mrr_use_grades_two_and_three():
    judgments = {"keep": 3, "useful": 2, "adjacent": 1}
    ranked = ["adjacent", "useful", "noise", "keep"]
    assert recall_at(ranked, judgments, cutoff=5) == 1.0
    assert recall_at(ranked, judgments, cutoff=1) == 0.0
    assert mrr_at(ranked, judgments, cutoff=10) == 1 / 2
    assert mrr_at(["adjacent"], judgments, cutoff=10) == 0.0
