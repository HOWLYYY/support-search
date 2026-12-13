import json
from collections import defaultdict
from pathlib import Path

from support_search.corpus import load_tickets

ROOT = Path(__file__).resolve().parents[1]


def test_corpus_size_categories_and_unique_ids():
    tickets = load_tickets()
    ids = [ticket["id"] for ticket in tickets]
    categories = {ticket["category"] for ticket in tickets}
    assert 180 <= len(tickets) <= 220
    assert len(ids) == len(set(ids))
    assert 6 <= len(categories) <= 8
    assert len({ticket["title"] for ticket in tickets}) == len(tickets)
    assert len({ticket["body"] for ticket in tickets}) == len(tickets)


def test_splits_do_not_share_an_intent_and_every_query_has_a_useful_ticket():
    payload = json.loads((ROOT / "data" / "queries.json").read_text(encoding="utf-8"))
    known = {ticket["id"] for ticket in load_tickets()}
    by_split = defaultdict(list)
    intents = defaultdict(set)
    for query in payload["queries"]:
        by_split[query["split"]].append(query)
        intents[query["intent"]].add(query["split"])
        grades = [item["grade"] for item in query["judgments"]]
        assert any(grade >= 2 for grade in grades)
        assert all(item["ticket_id"] in known for item in query["judgments"])
        assert all(item["why"].strip() for item in query["judgments"] if item["grade"] > 0)
    assert len(by_split["dev"]) == 30
    assert len(by_split["test"]) == 20
    assert all(len(splits) == 1 for splits in intents.values())
    assert payload["negatives"]
    assert all("judgments" not in item for item in payload["negatives"])
    assert [item["id"] for item in payload["negatives"]] == ["N01", "N02", "N03", "N04"]


def test_typo_probes_stay_outside_the_graded_benchmark():
    payload = json.loads((ROOT / "data" / "queries.json").read_text(encoding="utf-8"))
    probes = json.loads((ROOT / "data" / "typo_probes.json").read_text(encoding="utf-8"))
    graded_ids = {query["id"] for query in payload["queries"]}
    graded_text = {query["text"] for query in payload["queries"]}
    assert probes["probes"]
    assert all("typo" not in query["intent"] for query in payload["queries"])
    misspellings = ("DOC-4421", "transmited", "cheksum", "Passprot", "croped")
    for probe in probes["probes"]:
        assert probe["id"] not in graded_ids
        assert probe["text"] not in graded_text
        assert any(token in probe["text"] for token in misspellings)


def test_review_copy_is_generated_from_queries_json():
    from support_search.eval_cmd import QUERIES_PATH
    from support_search.review_doc import render

    assert QUERIES_PATH == ROOT / "data" / "queries.json"
    assert (ROOT / "data" / "review.md").read_text(encoding="utf-8") == render()


def test_t20_grade_stays_two_and_disclosed_sensitivity_matches_the_saved_ranking():
    from support_search.review_doc import render
    from support_search.sensitivity import t20_grade_one, t20_paragraph

    payload = json.loads((ROOT / "data" / "queries.json").read_text(encoding="utf-8"))
    query = next(item for item in payload["queries"] if item["id"] == "T20")
    grades = {item["ticket_id"]: item["grade"] for item in query["judgments"]}
    assert grades["T-SET-13"] == 2
    bench = json.loads((ROOT / "data" / "benchmark.json").read_text(encoding="utf-8"))
    facts = t20_grade_one(bench, payload)
    assert facts["ranks"] == {"lexical": None, "semantic": 4, "hybrid": 5}
    assert {mode: f"{value:.4f}" for mode, value in facts["ndcg@10"].items()} == {
        "lexical": "0.9172",
        "semantic": "0.8965",
        "hybrid": "0.9156",
    }
    assert f"{facts['lexical_recall@5']:.3f}" == "0.900"
    assert facts["hybrid_vs_lexical"] == {"wins": 9, "ties": 8, "losses": 3}
    paragraph = t20_paragraph(facts)
    assert "0.9172" in paragraph and "0.9156" in paragraph
    assert paragraph in render(payload, bench)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "0.9172" in readme and "0.9156" in readme
