"""Benchmark the same search function the API uses. Refuses the hash encoder."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path

from support_search.corpus import CORPUS_PATH, corpus_sha256, load_tickets
from support_search.encoder import build_encoder
from support_search.metrics import mean, mrr_at, ndcg_at, recall_at
from support_search.ready import lexical_ready, semantic_ready
from support_search.search import search
from support_search.settings import MODEL_NAME, MODEL_REVISION, params
from support_search.stores import elasticsearch, qdrant

ROOT = Path(__file__).resolve().parents[2]
# Only judgment file. data/review.md is a generated reading copy and is not scored.
QUERIES_PATH = ROOT / "data" / "queries.json"
OUT_PATH = ROOT / "data" / "benchmark.json"


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def judgments_of(query: dict) -> dict[str, int]:
    return {item["ticket_id"]: int(item["grade"]) for item in query["judgments"]}


def evaluate(split: str) -> dict:
    payload = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))
    queries = [query for query in payload["queries"] if query["split"] == split]
    if not queries:
        raise SystemExit(f"no queries in split {split}")
    es = elasticsearch()
    vectors = qdrant()
    # Refuse a stale index before the encoder can load or download weights.
    ok, reason = lexical_ready(es, MODEL_REVISION)
    if ok:
        ok, reason = semantic_ready(vectors, MODEL_REVISION)
    if not ok:
        raise SystemExit(f"cannot benchmark incompatible indexes: {reason}")
    encoder = build_encoder()
    if encoder.name != MODEL_NAME:
        raise SystemExit("published evaluation must use the real MiniLM encoder")
    modes = ("lexical", "semantic", "hybrid")
    per_mode = {mode: [] for mode in modes}
    rows = []
    for query in queries:
        grades = judgments_of(query)
        if not any(grade >= 2 for grade in grades.values()):
            raise SystemExit(f"{query['id']} has no useful document")
        result = {"id": query["id"], "intent": query["intent"], "text": query["text"], "modes": {}}
        for mode in modes:
            hits = search(es, vectors, encoder, query["text"], mode, 10)
            ids = [hit["ticket_id"] for hit in hits]
            stats = {
                "ndcg@10": ndcg_at(ids, grades, 10),
                "recall@5": recall_at(ids, grades, 5),
                "mrr@10": mrr_at(ids, grades, 10),
                "ids": ids,
                "hits": [
                    {
                        "ticket_id": hit["ticket_id"],
                        "title": hit["title"],
                        "snippet": hit["snippet"],
                        "score": hit["score"],
                        "ranks": hit["ranks"],
                    }
                    for hit in hits
                ],
            }
            result["modes"][mode] = stats
            per_mode[mode].append(stats)
        rows.append(result)
    summary = {}
    for mode in modes:
        summary[mode] = {
            "ndcg@10": mean([item["ndcg@10"] for item in per_mode[mode]]),
            "recall@5": mean([item["recall@5"] for item in per_mode[mode]]),
            "mrr@10": mean([item["mrr@10"] for item in per_mode[mode]]),
        }
    wins = ties = losses = 0
    for row in rows:
        hybrid = row["modes"]["hybrid"]["ndcg@10"]
        lexical = row["modes"]["lexical"]["ndcg@10"]
        if hybrid > lexical + 1e-9:
            wins += 1
        elif lexical > hybrid + 1e-9:
            losses += 1
        else:
            ties += 1
    return {
        "split": split,
        "queries": len(rows),
        "summary": summary,
        "hybrid_vs_lexical": {"wins": wins, "ties": ties, "losses": losses},
        "rows": rows,
        "params": params(),
        "model_name": MODEL_NAME,
        "model_revision": MODEL_REVISION,
        "corpus_sha256": corpus_sha256(load_tickets()),
        "corpus_bytes_sha256": file_sha(CORPUS_PATH),
        "queries_sha256": file_sha(QUERIES_PATH),
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def main() -> None:
    split = sys.argv[1] if len(sys.argv) > 1 else "test"
    if split == "all":
        dev = evaluate("dev")
        test = evaluate("test")
        report = {"dev": dev, "test": test}
        OUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"wrote {OUT_PATH}")
        print(json.dumps({"dev": dev["summary"], "test": test["summary"], "test_vs": test["hybrid_vs_lexical"]}, indent=2))
        return
    report = evaluate(split)
    print(json.dumps({"split": split, "summary": report["summary"], "hybrid_vs_lexical": report["hybrid_vs_lexical"]}, indent=2))


if __name__ == "__main__":
    main()
