"""Warm the API, then record p50 and p95. The first request is reported separately."""

import json
import os
import platform
import time
import urllib.request

BASE = os.environ["SEARCH_BASE"]
KEY = os.environ["SUPPORT_API_KEY"]
QUERIES = [
    "DOC-4412",
    "Payout marked settled on Friday and the balance still has not moved after a long weekend",
    "The transfer says completed but my shop hasn't received anything",
    "New merchant payout is missing ten percent",
    "Password form never works because the company uses single sign-on",
]


def once(query: str, mode: str) -> float:
    url = f"{BASE}/search?q={urllib.parse.quote(query)}&mode={mode}&size=5"
    request = urllib.request.Request(url, headers={"X-API-Key": KEY})
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()
        if response.status != 200:
            raise SystemExit(response.status)
    return (time.perf_counter() - started) * 1000


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((p / 100) * (len(ordered) - 1))))
    return ordered[index]


def main() -> None:
    import urllib.parse

    cold = once(QUERIES[0], "hybrid")
    for _ in range(10):
        for mode in ("lexical", "semantic", "hybrid"):
            once(QUERIES[_ % len(QUERIES)], mode)
    samples = []
    for _ in range(20):
        for query in QUERIES:
            for mode in ("semantic", "hybrid"):
                samples.append(once(query, mode))
    report = {
        "cold_start_ms": round(cold, 1),
        "warmup_requests": 30,
        "measured_requests": len(samples),
        "concurrency": 1,
        "modes": ["semantic", "hybrid"],
        "p50_ms": round(percentile(samples, 50), 1),
        "p95_ms": round(percentile(samples, 95), 1),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
