"""Export saved examples from the benchmark, never from a live search."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
NOTES = {
    "D01": "All three modes miss the useful ticket. The wording shares almost no tokens with the "
           "holiday-settlement ticket, and MiniLM does not bridge that gap.",
    "D02": "Closer wording. Lexical and hybrid put the holiday-settlement ticket first. "
           "Semantic ranks it second, behind the account-name hold.",
    "D03": "All three modes find the cropped passport first. BM25 returns just three tickets: "
           "two mention DOC-4412 only to rule it out.",
    "T04": "Hybrid loss on the test split. Lexical leads with the rolling-reserve ticket. "
           "Semantic prefers the 70/30 account split, and fusion follows it.",
    "T20": "Hybrid gain on the test split. All modes rank the checksum ticket first. "
           "Fusion also finds the related bank-file rejection at #5, outside the lexical top ten.",
}


def main() -> None:
    report = json.loads((DATA / "benchmark.json").read_text(encoding="utf-8"))
    labels = (DATA / "queries.json").read_bytes()
    test = report["test"]
    keys = ("model_name", "model_revision", "corpus_sha256", "queries_sha256", "params")
    if any(report["dev"][key] != test[key] for key in keys):
        raise SystemExit("dev and test have incompatible benchmark settings")
    if hashlib.sha256(labels).hexdigest() != test["queries_sha256"]:
        raise SystemExit("the labels have changed; rerun the benchmark first")
    if hashlib.sha256((DATA / "tickets.json").read_bytes()).hexdigest() != test["corpus_bytes_sha256"]:
        raise SystemExit("the corpus has changed; rerun the benchmark first")
    rows = {row["id"]: row for split in report.values() for row in split["rows"]}
    queries = []
    for query in json.loads(labels)["queries"]:
        key = query["id"]
        if key not in NOTES:
            continue
        modes = rows[key]["modes"]
        queries.append({
            "id": key,
            "split": query["split"],
            "text": query["text"],
            "note": NOTES[key],
            "judgments": query["judgments"],
            "modes": {mode: stats["hits"][:5] for mode, stats in modes.items()},
            "ndcg": {mode: stats["ndcg@10"] for mode, stats in modes.items()},
        })
    export = {
        "saved_results": True,
        "disclaimer": "Saved output of one local run. Not a live search. Synthetic tickets and synthetic "
                      "labels, not a human-reviewed gold set.",
        **{key: test[key] for key in keys},
        "test_summary": test["summary"],
        "hybrid_vs_lexical": test["hybrid_vs_lexical"],
        "latency": json.loads((DATA / "latency.json").read_text(encoding="utf-8")),
        "queries": queries,
    }
    (ROOT / "docs" / "results.json").write_text(json.dumps(export, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
