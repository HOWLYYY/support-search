"""Warm the API, then record p50 and p95.

cold_start_ms is the first hybrid search only when /health reports that the
encoder is not loaded. first_request_ms is always this script's first search.
/ready loads the model, so a search after /ready is not a cold start.
client is this process. server is the API process reported by /health.
"""

import json
import os
import platform
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUERIES = [
    "DOC-4412",
    "Payout marked settled on Friday and the balance still has not moved after a long weekend",
    "The transfer says completed but my shop hasn't received anything",
    "New merchant payout is missing ten percent",
    "Password form never works because the company uses single sign-on",
]
NOTE = (
    "cold_start_ms is set only when /health reported encoder_loaded false before the first search. "
    "That hybrid request loads the model. first_request_ms is always this script's first search; "
    "after /ready the encoder is already loaded, cold_start_ms is null, and first_request_ms is not a cold start. "
    "Percentiles exclude the first request and the warmup. "
    "client is the process running this script. server is the API process from /health. "
    "This script does not delete the model cache."
)

BASE = ""
KEY = ""


def once(query: str, mode: str) -> float:
    url = f"{BASE}/search?q={urllib.parse.quote(query)}&mode={mode}&size=5"
    request = urllib.request.Request(url, headers={"X-API-Key": KEY})
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()
        if response.status != 200:
            raise SystemExit(response.status)
    return (time.perf_counter() - started) * 1000


def fetch_json(path: str) -> dict:
    request = urllib.request.Request(BASE + path)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((p / 100) * (len(ordered) - 1))))
    return ordered[index]


def client_hardware() -> dict:
    info = {"cpu": platform.processor() or platform.machine(), "ram_bytes": None}
    try:
        brand = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True, timeout=2).strip()
        if brand:
            info["cpu"] = brand
        info["ram_bytes"] = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip())
        return info
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                info["ram_bytes"] = int(line.split()[1]) * 1024
                break
    except (OSError, IndexError, ValueError):
        pass
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                brand = line.split(":", 1)[1].strip()
                if brand:
                    info["cpu"] = brand
                break
    except (OSError, IndexError):
        pass
    return info


def client_runtime() -> dict:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        **client_hardware(),
    }


def server_from_health(health: dict) -> dict:
    required = ("platform", "machine", "python", "cpu", "ram_bytes", "encoder_loaded")
    missing = [key for key in required if key not in health]
    if missing:
        raise SystemExit(
            "/health is missing "
            + ", ".join(missing)
            + "; refusing to record the client machine as the API"
        )
    return {
        "platform": health["platform"],
        "machine": health["machine"],
        "python": health["python"],
        "cpu": health["cpu"],
        "ram_bytes": health["ram_bytes"],
    }


def measurement_record(
    *,
    first_ms: float,
    encoder_loaded: bool,
    samples: list[float],
    client: dict,
    server: dict,
    corpus_tickets: int,
    warmup_requests: int = 30,
) -> dict:
    return {
        "cold_start_ms": None if encoder_loaded else round(first_ms, 1),
        "first_request_ms": round(first_ms, 1),
        "encoder_loaded_before_first_request": bool(encoder_loaded),
        "warmup_requests": warmup_requests,
        "measured_requests": len(samples),
        "concurrency": 1,
        "modes": ["semantic", "hybrid"],
        "p50_ms": round(percentile(samples, 50), 1),
        "p95_ms": round(percentile(samples, 95), 1),
        "client": client,
        "server": server,
        "corpus_tickets": corpus_tickets,
        "note": NOTE,
    }


def main() -> None:
    global BASE, KEY
    BASE = os.environ["SEARCH_BASE"].rstrip("/")
    KEY = os.environ["SUPPORT_API_KEY"]
    health = fetch_json("/health")
    encoder_loaded = bool(health["encoder_loaded"])
    if encoder_loaded:
        print(
            "encoder already loaded; cold_start_ms is null. "
            "Start a fresh API process and do not call /ready before this script.",
            file=sys.stderr,
        )
    first = once(QUERIES[0], "hybrid")
    for _ in range(10):
        for mode in ("lexical", "semantic", "hybrid"):
            once(QUERIES[_ % len(QUERIES)], mode)
    samples = []
    for _ in range(20):
        for query in QUERIES:
            for mode in ("semantic", "hybrid"):
                samples.append(once(query, mode))
    report = measurement_record(
        first_ms=first,
        encoder_loaded=encoder_loaded,
        samples=samples,
        client=client_runtime(),
        server=server_from_health(health),
        corpus_tickets=len(json.loads((ROOT / "data" / "tickets.json").read_text(encoding="utf-8"))["tickets"]),
    )
    text = json.dumps(report, indent=2) + "\n"
    (ROOT / "data" / "latency.json").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
