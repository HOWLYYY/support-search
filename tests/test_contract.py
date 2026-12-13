import os

import pytest
from fastapi.testclient import TestClient

API_KEY = os.environ.setdefault("SUPPORT_API_KEY", "test-key")
os.environ.setdefault("SUPPORT_ENCODER", "hash")

from support_search.api import app  # noqa: E402
from support_search.encoder import HashEncoder


@pytest.fixture
def client():
    return TestClient(app)


def test_missing_and_wrong_key_are_unauthorized(client):
    missing = client.get("/search", params={"q": "payout"})
    wrong = client.get("/search", params={"q": "payout"}, headers={"X-API-Key": "nope"})
    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert missing.json() == {"error": "unauthorized"}
    assert wrong.json() == {"error": "unauthorized"}
    non_ascii = client.get("/search?q=payout", headers=[(b"X-API-Key", b"\xc3\xa4")])
    assert non_ascii.status_code == 401
    assert client.get("/search").status_code == 401


def test_blank_long_and_invalid_parameters_are_bad_requests(client):
    headers = {"X-API-Key": API_KEY}
    assert client.get("/search", params={"mode": "hybrid"}, headers=headers).status_code == 400
    assert client.get("/search", params={"q": "   "}, headers=headers).status_code == 400
    assert client.get("/search", params={"q": "a" * 301}, headers=headers).status_code == 400
    assert client.get("/search", params={"q": "payout", "mode": "query_string"}, headers=headers).status_code == 400
    assert client.get("/search", params={"q": "payout", "size": 0}, headers=headers).status_code == 400
    assert client.get("/search", params={"q": "payout", "size": "abc"}, headers=headers).status_code == 400
    assert client.get("/search", params={"q": "payout", "size": "abc"}, headers=headers).json() == {"error": "bad_request"}
    for size in ("2.0", "21"):
        response = client.get("/search", params={"q": "payout", "size": size}, headers=headers)
        assert response.status_code == 400
        assert response.json() == {"error": "bad_request"}


def test_dependency_failure_does_not_return_partial_hybrid(client, monkeypatch):
    def offline():
        raise TimeoutError

    monkeypatch.setattr("support_search.api.elasticsearch", offline)
    response = client.get("/search?q=payout", headers={"X-API-Key": API_KEY})
    assert response.status_code == 503
    assert response.json() == {"error": "unavailable", "reason": "dependency"}
    assert client.get("/ready").status_code == 503
    assert client.get("/health").status_code == 200


def test_lexical_does_not_call_the_encoder(client, monkeypatch):
    class Boom:
        revision = "hash-v1"

        def encode(self, _texts):
            raise AssertionError("lexical called the encoder")

    monkeypatch.setattr("support_search.api._encoder", Boom())

    def ready(_es):
        return True, "ready"

    def hits(_es, _query, limit=50):
        return [{
            "ticket_id": "T-KYC-01",
            "title": "Identity document rejected with DOC-4412",
            "body": "The verification service returned DOC-4412.",
            "resolution": "Upload the full page.",
            "score": 4.2,
        }]

    monkeypatch.setattr("support_search.api._lexical_ready", ready)
    monkeypatch.setattr("support_search.search.lexical_hits", hits)
    response = client.get("/search", params={"q": "DOC-4412", "mode": "lexical", "size": 5}, headers={"X-API-Key": API_KEY})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "lexical"
    assert body["results"][0]["ticket_id"] == "T-KYC-01"
    assert body["results"][0]["ranks"] == {"lexical": 1}


def test_hash_encoder_is_normalized_and_stable():
    encoder = HashEncoder()
    first = encoder.encode(["holiday clearing"])[0]
    second = encoder.encode(["holiday clearing"])[0]
    assert len(first) == 384
    assert first == second
    norm = sum(value * value for value in first) ** 0.5
    assert norm == pytest.approx(1.0, abs=1e-6)


def test_health_does_not_require_a_key(client):
    assert client.get("/health").json() == {"status": "up"}


def test_ready_is_down_when_minilm_weights_are_missing(client, monkeypatch):
    """An empty model cache must not look ready. Semantic and hybrid then return 503 as well."""
    import support_search.api as api
    import support_search.encoder as encoder

    monkeypatch.setenv("SUPPORT_ENCODER", "minilm")
    monkeypatch.setattr(api, "_encoder", None)
    monkeypatch.setattr(encoder, "_model", None)

    calls = {"n": 0}

    def missing_weights():
        calls["n"] += 1
        raise OSError("model cache is empty")

    monkeypatch.setattr(encoder, "_load", missing_weights)
    monkeypatch.setattr(api, "readiness", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "semantic_ready", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "_lexical_ready", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "elasticsearch", lambda: object())
    monkeypatch.setattr(api, "qdrant", lambda: object())

    real_search = api.search

    def search_must_not_run(*_args, **_kwargs):
        raise AssertionError("search ran without model weights")

    monkeypatch.setattr(api, "search", search_must_not_run)

    ready = client.get("/ready")
    assert ready.status_code == 503
    assert ready.json() == {"error": "unavailable", "reason": "model"}

    headers = {"X-API-Key": API_KEY}
    for mode in ("semantic", "hybrid"):
        monkeypatch.setattr(api, "_encoder", None)
        response = client.get(
            "/search",
            params={"q": "payout delayed", "mode": mode, "size": 5},
            headers=headers,
        )
        assert response.status_code == 503
        assert response.json() == {"error": "unavailable", "reason": "model"}

    def hits(_es, _query, limit=50):
        return [{
            "ticket_id": "T-KYC-01",
            "title": "Identity document rejected with DOC-4412",
            "body": "The verification service returned DOC-4412.",
            "resolution": "Upload the full page.",
            "score": 4.2,
        }]

    monkeypatch.setattr(api, "search", real_search)
    monkeypatch.setattr("support_search.search.lexical_hits", hits)
    before = calls["n"]
    lexical = client.get(
        "/search",
        params={"q": "DOC-4412", "mode": "lexical", "size": 1},
        headers=headers,
    )
    assert lexical.status_code == 200
    assert lexical.json()["results"][0]["ticket_id"] == "T-KYC-01"
    assert calls["n"] == before
