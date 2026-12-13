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
    assert client.get("/health").json()["status"] == "up"


def test_health_reports_this_process_and_does_not_load_the_encoder(client, monkeypatch):
    import platform

    import support_search.api as api

    monkeypatch.setattr(api, "_encoder", None)

    def fail_load():
        raise AssertionError("health tried to build the encoder")

    monkeypatch.setattr(api, "build_encoder", fail_load)
    body = client.get("/health").json()
    assert body["status"] == "up"
    assert body["encoder_loaded"] is False
    assert body["python"] == platform.python_version()
    assert body["platform"] == platform.platform()
    assert body["machine"] == platform.machine()
    assert isinstance(body["cpu"], str) and body["cpu"]
    assert body["ram_bytes"] is None or isinstance(body["ram_bytes"], int)

    monkeypatch.setattr(api, "_encoder", HashEncoder())
    loaded = client.get("/health").json()
    assert loaded["encoder_loaded"] is True
    assert loaded["python"] == body["python"]


def test_ready_is_down_when_minilm_weights_are_missing(client, monkeypatch):
    """An empty model cache must not look ready. Semantic and hybrid then return 503 as well."""
    import support_search.api as api
    import support_search.encoder as encoder

    monkeypatch.setenv("SUPPORT_ENCODER", "minilm")
    monkeypatch.setattr(api, "_encoder", None)
    monkeypatch.setattr(api, "_encoder_retry_not_before", 0.0)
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
        monkeypatch.setattr(api, "_encoder_retry_not_before", 0.0)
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
    assert calls["n"] == 3
    before = calls["n"]
    lexical = client.get(
        "/search",
        params={"q": "DOC-4412", "mode": "lexical", "size": 1},
        headers=headers,
    )
    assert lexical.status_code == 200
    assert lexical.json()["results"][0]["ticket_id"] == "T-KYC-01"
    assert calls["n"] == before


def test_encoder_load_recovers_after_the_retry_interval_without_a_restart(client, monkeypatch):
    """A transient load failure must not stick. The clock is injected, so this test does not sleep."""
    import support_search.api as api

    clock = {"now": 1_000.0}
    builds = {"n": 0}
    encoders = []

    class Flaky:
        revision = "hash-v1"

        def ensure_available(self):
            if builds["n"] == 1:
                raise TimeoutError("temporary")

        def encode(self, _texts):
            return [[0.0] * 384]

    def factory():
        builds["n"] += 1
        encoder = Flaky()
        encoders.append(encoder)
        return encoder

    hit = {
        "ticket_id": "T-SET-04",
        "title": "Merchant settlement delayed by bank holiday",
        "snippet": "The Friday payout file was accepted and the bank holiday delayed settlement.",
        "resolution": "Wait for the next clearing window.",
        "score": 0.031,
        "ranks": {"semantic": 1},
    }
    seen = []

    def fake_search(_es, _vectors, encoder, _text, mode, _size):
        seen.append((mode, encoder))
        return [hit]

    monkeypatch.setattr(api, "_monotonic", lambda: clock["now"])
    monkeypatch.setattr(api, "_encoder", None)
    monkeypatch.setattr(api, "_encoder_retry_not_before", 0.0)
    monkeypatch.setattr(api, "build_encoder", factory)
    monkeypatch.setattr(api, "readiness", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "semantic_ready", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "_lexical_ready", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "elasticsearch", lambda: object())
    monkeypatch.setattr(api, "qdrant", lambda: object())
    monkeypatch.setattr(api, "search", fake_search)

    headers = {"X-API-Key": API_KEY}
    failed = client.get("/ready")
    assert failed.status_code == 503
    assert failed.json() == {"error": "unavailable", "reason": "model"}
    assert builds["n"] == 1

    held = client.get("/ready")
    assert held.status_code == 503
    assert held.json()["reason"] == "model"
    assert builds["n"] == 1

    clock["now"] = 1_000.0 + api.ENCODER_RETRY_SECONDS - 0.001
    still_held = client.get("/search", params={"q": "payout delayed", "mode": "semantic", "size": 1}, headers=headers)
    assert still_held.status_code == 503
    assert still_held.json()["reason"] == "model"
    assert builds["n"] == 1

    lexical = client.get("/search", params={"q": "DOC-4412", "mode": "lexical", "size": 1}, headers=headers)
    assert lexical.status_code == 200
    assert builds["n"] == 1

    clock["now"] = 1_000.0 + api.ENCODER_RETRY_SECONDS
    recovered = client.get("/ready")
    assert recovered.status_code == 200
    assert recovered.json() == {"status": "ready"}
    assert builds["n"] == 2

    again = client.get("/ready")
    assert again.status_code == 200
    assert builds["n"] == 2

    for mode in ("semantic", "hybrid"):
        response = client.get(
            "/search",
            params={"q": "payout delayed", "mode": mode, "size": 1},
            headers=headers,
        )
        assert response.status_code == 200
        assert response.json()["results"][0]["ticket_id"] == "T-SET-04"
    assert [mode for mode, _encoder in seen if mode != "lexical"] == ["semantic", "hybrid"]
    assert seen[-1][1] is encoders[1]
    assert encoders[0] is not encoders[1]


def test_wrong_dimension_is_not_cached_so_ready_stays_503(client, monkeypatch):
    """A rejected model must not stay in _model. The next /ready would otherwise return 200."""
    import support_search.api as api
    import support_search.encoder as encoder

    clock = {"now": 2_000.0}
    builds = {"n": 0}

    class Width:
        def __init__(self, width):
            self.width = width

        def get_sentence_embedding_dimension(self):
            return self.width

    def loader():
        builds["n"] += 1
        if builds["n"] < 3:
            return Width(encoder.MODEL_DIM + 1)
        return Width(encoder.MODEL_DIM)

    monkeypatch.setenv("SUPPORT_ENCODER", "minilm")
    monkeypatch.setattr(api, "_monotonic", lambda: clock["now"])
    monkeypatch.setattr(api, "_encoder", None)
    monkeypatch.setattr(api, "_encoder_retry_not_before", 0.0)
    monkeypatch.setattr(encoder, "_model", None)
    monkeypatch.setattr(encoder, "_open_model", loader)
    monkeypatch.setattr(api, "readiness", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "elasticsearch", lambda: object())
    monkeypatch.setattr(api, "qdrant", lambda: object())

    first = client.get("/ready")
    assert first.status_code == 503
    assert first.json() == {"error": "unavailable", "reason": "model"}
    assert encoder._model is None
    assert builds["n"] == 1

    clock["now"] = 2_000.0 + api.ENCODER_RETRY_SECONDS
    second = client.get("/ready")
    assert second.status_code == 503
    assert second.json() == {"error": "unavailable", "reason": "model"}
    assert encoder._model is None
    assert builds["n"] == 2

    clock["now"] = 2_000.0 + (2 * api.ENCODER_RETRY_SECONDS)
    third = client.get("/ready")
    assert third.status_code == 200
    assert third.json() == {"status": "ready"}
    assert encoder._model is not None
    assert encoder._model.get_sentence_embedding_dimension() == encoder.MODEL_DIM
    assert builds["n"] == 3

    fourth = client.get("/ready")
    assert fourth.status_code == 200
    assert builds["n"] == 3


def test_encoder_retry_is_measured_from_the_error(client, monkeypatch):
    """A slow failed load must not spend the pause. The clock moves inside the loader and this test does not sleep."""
    import support_search.api as api

    started = 8_000.0
    load_seconds = 20.0
    clock = {"now": started}
    builds = {"n": 0}

    class SlowFail:
        revision = "hash-v1"

        def ensure_available(self):
            if builds["n"] == 1:
                clock["now"] = started + load_seconds
                raise TimeoutError("temporary")

        def encode(self, _texts):
            return [[0.0] * 384]

    def factory():
        builds["n"] += 1
        return SlowFail()

    monkeypatch.setattr(api, "_monotonic", lambda: clock["now"])
    monkeypatch.setattr(api, "_encoder", None)
    monkeypatch.setattr(api, "_encoder_retry_not_before", 0.0)
    monkeypatch.setattr(api, "build_encoder", factory)
    monkeypatch.setattr(api, "readiness", lambda *_args, **_kwargs: (True, "ready"))
    monkeypatch.setattr(api, "elasticsearch", lambda: object())
    monkeypatch.setattr(api, "qdrant", lambda: object())

    failed = client.get("/ready")
    assert failed.status_code == 503
    assert failed.json() == {"error": "unavailable", "reason": "model"}
    assert builds["n"] == 1
    assert clock["now"] == started + load_seconds
    error_at = clock["now"]
    assert api._encoder_retry_not_before == pytest.approx(error_at + api.ENCODER_RETRY_SECONDS)

    clock["now"] = started + api.ENCODER_RETRY_SECONDS
    held = client.get("/ready")
    assert held.status_code == 503
    assert held.json()["reason"] == "model"
    assert builds["n"] == 1

    clock["now"] = error_at + api.ENCODER_RETRY_SECONDS - 0.001
    still_held = client.get("/ready")
    assert still_held.status_code == 503
    assert builds["n"] == 1

    clock["now"] = error_at + api.ENCODER_RETRY_SECONDS
    recovered = client.get("/ready")
    assert recovered.status_code == 200
    assert recovered.json() == {"status": "ready"}
    assert builds["n"] == 2
