"""Run typo probes that are not part of the graded dev or test splits.

data/typo_probes.json is not read by the benchmark. Do not copy these queries into
data/queries.json without rerunning evaluation and reporting the new numbers.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from support_search.encoder import build_encoder
from support_search.probes import search_report
from support_search.review_doc import ROOT
from support_search.settings import MODEL_NAME
from support_search.stores import elasticsearch, qdrant

PROBES_PATH = ROOT / "data" / "typo_probes.json"


def main() -> None:
    payload = json.loads(PROBES_PATH.read_text(encoding="utf-8"))
    graded_text = {
        query["text"]
        for query in json.loads((ROOT / "data" / "queries.json").read_text(encoding="utf-8"))["queries"]
    }
    probes = payload["probes"]
    if any(probe["text"] in graded_text for probe in probes):
        raise SystemExit("a typo probe duplicates a graded query")
    encoder = build_encoder()
    report = search_report(elasticsearch(), qdrant(), encoder, probes, size=5)
    summary = {
        "encoder": encoder.name,
        "published_model": encoder.name == MODEL_NAME,
        "scored_in_benchmark": False,
        "note": payload["note"],
        "queries": [
            {
                "id": row["id"],
                "text": row["text"],
                "counts": {mode: len(hits) for mode, hits in row["modes"].items()},
                "top": {
                    mode: [{"ticket_id": hit["ticket_id"], "title": hit["title"]} for hit in hits[:3]]
                    for mode, hits in row["modes"].items()
                },
            }
            for row in report
        ],
    }
    text = json.dumps(summary, indent=2)
    print(text)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text + "\n", encoding="utf-8")
    for item in summary["queries"]:
        if item["counts"]["semantic"] != 5 or item["counts"]["hybrid"] != 5:
            raise SystemExit("semantic search did not return nearest tickets for a typo probe")


if __name__ == "__main__":
    main()
