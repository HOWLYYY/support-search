"""The latency record must not call a warm first search a cold start, or the client a server."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_latency():
    spec = importlib.util.spec_from_file_location("latency_script", ROOT / "scripts" / "latency.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_cold_start_is_recorded_only_when_the_encoder_was_not_loaded():
    latency = load_latency()
    client = {"platform": "client-os", "machine": "arm64", "python": "3.13.18", "cpu": "client-cpu", "ram_bytes": 16}
    server = {"platform": "server-os", "machine": "aarch64", "python": "3.11.11", "cpu": "server-cpu", "ram_bytes": 8}
    samples = [10.0, 20.0, 30.0]
    cold = latency.measurement_record(
        first_ms=1000.06,
        encoder_loaded=False,
        samples=samples,
        client=client,
        server=server,
        corpus_tickets=186,
    )
    assert cold["cold_start_ms"] == 1000.1
    assert cold["first_request_ms"] == 1000.1
    assert cold["encoder_loaded_before_first_request"] is False
    assert cold["measured_requests"] == 3
    assert cold["p50_ms"] == 20.0
    assert cold["p95_ms"] == 30.0
    assert cold["client"]["python"] == "3.13.18"
    assert cold["server"]["python"] == "3.11.11"
    assert cold["client"]["platform"] != cold["server"]["platform"]

    warm = latency.measurement_record(
        first_ms=12.34,
        encoder_loaded=True,
        samples=samples,
        client=client,
        server=server,
        corpus_tickets=186,
    )
    assert warm["cold_start_ms"] is None
    assert warm["first_request_ms"] == 12.3
    assert warm["encoder_loaded_before_first_request"] is True


def test_server_facts_are_taken_from_health_and_a_partial_body_is_refused():
    latency = load_latency()
    health = {
        "status": "up",
        "platform": "Linux-6.1",
        "machine": "aarch64",
        "python": "3.11.11",
        "cpu": "container-cpu",
        "ram_bytes": 1024,
        "encoder_loaded": False,
    }
    assert latency.server_from_health(health) == {
        "platform": "Linux-6.1",
        "machine": "aarch64",
        "python": "3.11.11",
        "cpu": "container-cpu",
        "ram_bytes": 1024,
    }
    with pytest.raises(SystemExit):
        latency.server_from_health({"status": "up", "python": "3.13.18"})
