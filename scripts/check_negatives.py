"""Run the four ungraded negative queries through the same search function as HTTP.

There is no abstention threshold. An off-topic query still returns nearest tickets.
Those hits are not relevant answers. This script does not change nDCG.
"""

from __future__ import annotations

import json
import sys

from support_search.encoder import build_encoder
from support_search.probes import search_report
from support_search.review_doc import QUERIES_PATH
from support_search.settings import MODEL_NAME
from support_search.stores import elasticsearch, qdrant


def main() -> None:
    payload = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))
    encoder = build_encoder()
    report = search_report(elasticsearch(), qdrant(), encoder, payload["negatives"], size=5)
    summary = {
        "encoder": encoder.name,
        "published_model": encoder.name == MODEL_NAME,
        "abstention": False,
        "note": (
            "Each list is the nearest tickets. None of these queries has a relevant ticket. "
            "An empty list would mean that branch found nothing, not that the service refused the question."
        ),
        "queries": [
            {
                "id": row["id"],
                "text": row["text"],
                "counts": {mode: len(hits) for mode, hits in row["modes"].items()},
                "ids": {mode: [hit["ticket_id"] for hit in hits] for mode, hits in row["modes"].items()},
            }
            for row in report
        ],
    }
    print(json.dumps(summary, indent=2))
    short = [item for item in summary["queries"] if any(count != 5 for count in item["counts"].values())]
    if short:
        print("expected 5 nearest tickets in every mode", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
