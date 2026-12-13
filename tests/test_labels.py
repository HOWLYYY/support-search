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
