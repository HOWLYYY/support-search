"""Render data/review.md from data/queries.json. The benchmark never reads the copy."""

from __future__ import annotations

import json
from pathlib import Path

from support_search.sensitivity import t20_grade_one, t20_paragraph

ROOT = Path(__file__).resolve().parents[2]
QUERIES_PATH = ROOT / "data" / "queries.json"
BENCHMARK_PATH = ROOT / "data" / "benchmark.json"


def render(payload: dict | None = None, benchmark: dict | None = None) -> str:
    if payload is None:
        payload = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))
    if benchmark is None:
        benchmark = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    disclosure = t20_paragraph(t20_grade_one(benchmark, payload))
    lines = [
        "# Label review",
        "",
        "Reading copy of `data/queries.json`. The benchmark reads `data/queries.json` only. "
        "Editing this file does not change any score. Change a grade in `data/queries.json`, then regenerate:",
        "",
        "```bash",
        "PYTHONPATH=src python scripts/export_review.py",
        "```",
        "",
        payload["note"],
        "",
        "Grades: 3 right cause and action, 2 practically useful, 1 adjacent topic, 0 irrelevant. "
        "Tickets that are not listed are treated as 0.",
        "",
        "The 50 graded queries contain no deliberate typos. Typo probes live in `data/typo_probes.json` "
        "and are not scored. The negative queries at the bottom have no relevant ticket and are not part of nDCG. "
        "Search has no abstention threshold, so those queries still return nearest tickets. "
        "Check that with `PYTHONPATH=src python scripts/check_negatives.py`.",
        "",
    ]
    for query in payload["queries"]:
        lines.append(f"## {query['id']} ({query['split']}, {query['intent']})")
        lines.append("")
        lines.append(query["text"])
        lines.append("")
        for item in query["judgments"]:
            lines.append(f"- {item['ticket_id']} grade {item['grade']}: {item['why']}")
        if query["id"] == "T20":
            lines.append("")
            lines.append(disclosure)
        lines.append("")
    lines.append("## Negatives")
    lines.append("")
    lines.append("These have no relevant ticket and are not part of nDCG. Do not add judgments here.")
    lines.append("")
    for item in payload["negatives"]:
        lines.append(f"- {item['id']}: {item['text']}")
    lines.append("")
    return "\n".join(lines)
