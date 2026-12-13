"""Counterfactual metrics for one saved label. Does not search and does not edit grades."""

from __future__ import annotations

from support_search.metrics import mean, ndcg_at, recall_at

MODES = ("lexical", "semantic", "hybrid")
TICKET = "T-SET-13"
QUERY = "T20"


def t20_grade_one(benchmark: dict, payload: dict) -> dict:
    """Test metrics if T20 judged T-SET-13 as grade 1. Rankings stay the saved ones."""
    by_id = {
        item["id"]: {judge["ticket_id"]: int(judge["grade"]) for judge in item["judgments"]}
        for item in payload["queries"]
        if item["split"] == "test"
    }
    row = next(item for item in benchmark["test"]["rows"] if item["id"] == QUERY)
    ranks = {}
    for mode in MODES:
        ids = row["modes"][mode]["ids"]
        ranks[mode] = ids.index(TICKET) + 1 if TICKET in ids else None
    per_mode = {mode: [] for mode in MODES}
    wins = ties = losses = 0
    lexical_recall = []
    for item in benchmark["test"]["rows"]:
        judged = dict(by_id[item["id"]])
        if item["id"] == QUERY:
            judged[TICKET] = 1
        scores = {}
        for mode in MODES:
            scores[mode] = ndcg_at(item["modes"][mode]["ids"], judged, 10)
            per_mode[mode].append(scores[mode])
        lexical_recall.append(recall_at(item["modes"]["lexical"]["ids"], judged, 5))
        if scores["hybrid"] > scores["lexical"] + 1e-9:
            wins += 1
        elif scores["lexical"] > scores["hybrid"] + 1e-9:
            losses += 1
        else:
            ties += 1
    return {
        "ranks": ranks,
        "ndcg@10": {mode: round(mean(per_mode[mode]), 4) for mode in MODES},
        "lexical_recall@5": round(mean(lexical_recall), 4),
        "hybrid_vs_lexical": {"wins": wins, "ties": ties, "losses": losses},
        "published_lexical_recall@5": round(benchmark["test"]["summary"]["lexical"]["recall@5"], 4),
        "published_hybrid_vs_lexical": benchmark["test"]["hybrid_vs_lexical"],
    }


def t20_paragraph(facts: dict) -> str:
    """Reading-copy disclosure. Phrases follow the saved ranks so a rerun cannot leave a stale claim."""
    lexical = facts["ranks"]["lexical"]
    hybrid = facts["ranks"]["hybrid"]
    lexical_text = (
        "Lexical does not rank T-SET-13 in its top 10"
        if lexical is None
        else f"Lexical ranks T-SET-13 at {lexical}"
    )
    hybrid_text = (
        "hybrid does not rank it in its top 10"
        if hybrid is None
        else f"hybrid ranks it at {hybrid}"
    )
    if lexical is None and hybrid is not None:
        penalty = "A grade of 2 penalizes lexical for missing it, while hybrid still receives credit at that rank."
    elif lexical is None:
        penalty = "A grade of 2 penalizes the modes that miss it."
    else:
        penalty = "The retrieved lists contain the ticket, so the grade changes the gain on a hit rather than a miss."
    ndcg = facts["ndcg@10"]
    versus = facts["hybrid_vs_lexical"]
    published = facts["published_hybrid_vs_lexical"]
    if versus == published:
        outcome = f"Wins, ties, and losses stay {versus['wins']}, {versus['ties']}, and {versus['losses']}."
    else:
        outcome = (
            f"Wins, ties, and losses become {versus['wins']}, {versus['ties']}, and {versus['losses']} "
            f"(published {published['wins']}, {published['ties']}, {published['losses']})."
        )
    return (
        "T-SET-13 stays grade 2. The payout also never left the account: the bank file was rejected "
        "before transmission, and the operator adds the missing BIC and sends that file once. "
        "It is not grade 3, because this query is an IBAN checksum failure and the empty field on "
        "T-SET-13 is the BIC, so the merchant is not asked to re-enter the IBAN. "
        "The grade was not lowered to 1. "
        f"{lexical_text}, and {hybrid_text}. {penalty} "
        "Recomputing nDCG@10 on this saved test ranking with that grade set to 1 gives "
        f"lexical {ndcg['lexical']:.4f}, semantic {ndcg['semantic']:.4f}, and hybrid {ndcg['hybrid']:.4f}. "
        f"Lexical Recall@5 moves from {facts['published_lexical_recall@5']:.3f} to {facts['lexical_recall@5']:.3f}. "
        f"{outcome}"
    )


def t20_demo_note(facts: dict) -> str:
    lexical = facts["ranks"]["lexical"]
    hybrid = facts["ranks"]["hybrid"]
    ndcg = facts["ndcg@10"]
    lexical_text = (
        "Lexical does not rank the missing-BIC ticket in the top ten. "
        if lexical is None
        else f"Lexical ranks the missing-BIC ticket at {lexical}. "
    )
    hybrid_text = (
        "Fusion does not rank it in the top ten. "
        if hybrid is None
        else f"Fusion ranks it at {hybrid}. "
    )
    return (
        "Hybrid gain on this labeling. All modes rank the checksum ticket first. "
        f"{lexical_text}{hybrid_text}"
        "That ticket stays grade 2 because the payout also never left and the operator still corrects a bank field and sends once. "
        "The empty field is the BIC, not the checksum, so it is not grade 3. "
        "On this saved ranking, grade 1 instead of 2 makes test nDCG@10 "
        f"lexical {ndcg['lexical']:.4f} and hybrid {ndcg['hybrid']:.4f}."
    )
