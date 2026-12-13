"""Pinned search settings shared by the API, the indexer, and evaluation."""

import json
from pathlib import Path

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# Hugging Face commit. Apache-2.0. Mean pooling, 384 dimensions, L2-normalized.
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MODEL_DIM = 384
MODEL_LICENSE = "Apache-2.0"
MODEL_SOURCE = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2"

# Initial fusion parameters. Tuned values, if changed, are written to params.json
# only after the dev split is frozen.
RRF_K = 60
CANDIDATES = 50
TITLE_BOOST = 2.0

TICKETS_INDEX = "tickets"
META_INDEX = "support_meta"
COLLECTION = "tickets"
QUERY_MIN = 1
QUERY_MAX = 300
SIZE_MIN = 1
SIZE_MAX = 20
REQUEST_TIMEOUT_SECONDS = 2.0
MODES = ("lexical", "semantic", "hybrid")

_PARAMS = Path(__file__).resolve().parents[2] / "data" / "params.json"


def params() -> dict:
    data = json.loads(_PARAMS.read_text(encoding="utf-8"))
    return {
        "rrf_k": int(data["rrf_k"]),
        "candidates": int(data["candidates"]),
        "title_boost": float(data["title_boost"]),
    }
