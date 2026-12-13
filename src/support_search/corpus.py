"""Load the synthetic ticket corpus and its checksum."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_PATH = ROOT / "data" / "tickets.json"


def load_tickets(path: Path | None = None) -> list[dict]:
    raw = json.loads((path or CORPUS_PATH).read_text(encoding="utf-8"))
    tickets = raw["tickets"]
    ids = [ticket["id"] for ticket in tickets]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate ticket id")
    for ticket in tickets:
        for field in ("id", "category", "title", "body", "resolution"):
            if not str(ticket.get(field, "")).strip():
                raise ValueError(f"ticket {ticket.get('id')} missing {field}")
    return tickets


def corpus_sha256(tickets: list[dict] | None = None) -> str:
    rows = tickets if tickets is not None else load_tickets()
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def search_text(ticket: dict) -> str:
    """Text that both indexes score. The resolution is shown later, not searched."""
    return f"{ticket['title'].strip()}\n{ticket['body'].strip()}"
