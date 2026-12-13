"""Real Elasticsearch and Qdrant. The encoder is the deterministic hash stand-in."""

import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.integration

os.environ.setdefault("SUPPORT_ENCODER", "hash")
API_KEY = os.environ.setdefault("SUPPORT_API_KEY", "test-key")


@pytest.fixture(scope="module")
def indexed():
    if not os.environ.get("ELASTICSEARCH_URL") or not os.environ.get("QDRANT_URL"):
        pytest.skip("ELASTICSEARCH_URL and QDRANT_URL are required")
    from support_search.index_cmd import index_all

    index_all()
    index_all()
    yield


def test_reindex_does_not_duplicate(indexed):
    from support_search.stores import elasticsearch, qdrant

    es = elasticsearch()
    vectors = qdrant()
    from support_search.corpus import load_tickets

    expected = len(load_tickets())
    assert es.count(index="tickets")["count"] == expected
    assert vectors.count(collection_name="tickets", exact=True).count == expected
    ids = [hit["_id"] for hit in es.search(index="tickets", size=50)["hits"]["hits"]]
    assert len(ids) == len(set(ids))


def test_error_code_is_a_bm25_hit_and_hybrid_survives_an_empty_lexical_branch(indexed):
    from fastapi.testclient import TestClient

    from support_search.api import app

    client = TestClient(app)
    headers = {"X-API-Key": API_KEY}
    lexical = client.get("/search", params={"q": "DOC-4412", "mode": "lexical", "size": 5}, headers=headers)
    assert lexical.status_code == 200
    assert lexical.json()["results"][0]["ticket_id"] == "T-KYC-01"
    weird = client.get(
        "/search",
        params={"q": "zzzz-not-a-token-in-any-ticket", "mode": "hybrid", "size": 5},
        headers=headers,
    )
    assert weird.status_code == 200
    assert weird.json()["results"]
    assert weird.json()["results"][0]["ranks"] == {"semantic": 1}


def test_ready_fails_when_a_point_is_removed(indexed):
    from fastapi.testclient import TestClient

    from support_search.api import app
    from support_search.stores import point_id, qdrant

    vectors = qdrant()
    vectors.delete(collection_name="tickets", points_selector=[point_id("T-SET-01")])
    client = TestClient(app)
    ready = client.get("/ready")
    assert ready.status_code == 503
    response = client.get("/search?q=holiday&mode=semantic", headers={"X-API-Key": API_KEY})
    assert response.status_code == 503
    from support_search.index_cmd import index_all

    index_all()
    assert client.get("/ready").status_code == 200


def test_same_size_stale_indexes_are_rejected(indexed, monkeypatch):
    from fastapi.testclient import TestClient

    from support_search import corpus, encoder, eval_cmd, index_cmd
    from support_search.api import app

    rows = corpus.load_tickets()
    rows[-1]["title"] += " (previous edition)"
    try:
        with monkeypatch.context() as patch:
            patch.setattr(index_cmd, "load_tickets", lambda: rows)
            index_cmd.index_all()
        client = TestClient(app)
        assert client.get("/ready").status_code == 503
        for mode in ("lexical", "semantic", "hybrid"):
            result = client.get(f"/search?q=holiday&mode={mode}", headers={"X-API-Key": API_KEY})
            assert result.status_code == 503
        # A regression must fail before loading or downloading a model, including in CI.
        monkeypatch.setattr(encoder, "_load", lambda: pytest.fail("encoded against stale indexes"))
        monkeypatch.setenv("SUPPORT_ENCODER", "minilm")
        with pytest.raises(SystemExit, match="index"):
            eval_cmd.evaluate("test")
    finally:
        monkeypatch.setenv("SUPPORT_ENCODER", "hash")
        index_cmd.index_all()


def test_negative_queries_return_five_neighbors_without_abstaining(indexed):
    from support_search.encoder import build_encoder
    from support_search.probes import search_report
    from support_search.stores import elasticsearch, qdrant

    payload = json.loads((ROOT / "data" / "queries.json").read_text(encoding="utf-8"))
    report = search_report(elasticsearch(), qdrant(), build_encoder(), payload["negatives"], size=5)
    assert [row["id"] for row in report] == ["N01", "N02", "N03", "N04"]
    for row in report:
        assert "judgments" not in row
        for mode, hits in row["modes"].items():
            assert len(hits) == 5, (row["id"], mode, [hit["ticket_id"] for hit in hits])


def test_typo_probes_return_semantic_neighbors(indexed):
    from support_search.encoder import build_encoder
    from support_search.probes import search_report
    from support_search.stores import elasticsearch, qdrant

    probes = json.loads((ROOT / "data" / "typo_probes.json").read_text(encoding="utf-8"))["probes"]
    report = search_report(elasticsearch(), qdrant(), build_encoder(), probes, size=5)
    assert [row["id"] for row in report] == ["Y01", "Y02", "Y03"]
    for row in report:
        assert len(row["modes"]["semantic"]) == 5
        assert len(row["modes"]["hybrid"]) == 5
