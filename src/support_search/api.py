"""HTTP search. Access logs are off so the query string is not written."""

from __future__ import annotations

import logging
import os
import secrets

from fastapi import FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from support_search.encoder import build_encoder
from support_search.ready import readiness
from support_search.search import search
from support_search.settings import MODES, QUERY_MAX, QUERY_MIN, SIZE_MAX, SIZE_MIN
from support_search.stores import elasticsearch, qdrant

log = logging.getLogger("support_search")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

app = FastAPI(
    title="Support search",
    version="0.1.0",
    description=(
        "Independent experiment on synthetic support tickets. "
        "Lexical scores are BM25. Semantic scores are cosine similarity of "
        "sentence-transformers/all-MiniLM-L6-v2. Hybrid scores are reciprocal rank "
        "fusion and are not comparable with the other two."
    ),
)

_encoder = None


class Hit(BaseModel):
    ticket_id: str
    title: str
    snippet: str
    resolution: str = Field(description="Confirmed fix. It is not part of the indexed search text.")
    score: float = Field(description="BM25, cosine, or RRF. Do not compare absolute scores across modes.")
    ranks: dict[str, int] = Field(description="1-based rank in each branch that returned the ticket.")


class SearchResponse(BaseModel):
    mode: str
    results: list[Hit]


def _encoder_or_none():
    global _encoder
    if _encoder is None:
        try:
            _encoder = build_encoder()
        except Exception:
            log.warning("encoder unavailable")
            _encoder = False
    return _encoder if _encoder is not False else None


def _key_ok(header: str | None) -> bool:
    expected = os.environ.get("SUPPORT_API_KEY", "")
    if not expected or header is None:
        return False
    return secrets.compare_digest(header, expected)


@app.exception_handler(RequestValidationError)
async def bad_validation(_request: Request, _exc: RequestValidationError):
    return JSONResponse(status_code=400, content={"error": "bad_request"})


@app.get("/health", summary="Process is up. It does not mean search is ready.")
def health():
    return {"status": "up"}


@app.get("/ready", summary="Both indexes match the loaded corpus and this process's model.")
def ready():
    encoder = _encoder_or_none()
    if encoder is None:
        return JSONResponse(status_code=503, content={"error": "unavailable", "reason": "model"})
    try:
        ok, reason = readiness(elasticsearch(), qdrant(), encoder)
    except Exception:
        return JSONResponse(status_code=503, content={"error": "unavailable", "reason": "dependency"})
    if not ok:
        return JSONResponse(status_code=503, content={"error": "unavailable", "reason": reason})
    return {"status": "ready"}


@app.get("/search", response_model=SearchResponse, summary="Search synthetic tickets.")
def search_tickets(
    q: str = Query(description="Plain text. It is not Elasticsearch syntax. Trimmed length 1..300."),
    mode: str = Query(default="hybrid", description="lexical (BM25), semantic (cosine), or hybrid (RRF)."),
    size: int = Query(default=5, description="How many fused or branch hits to return, from 1 to 20."),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    if not _key_ok(x_api_key):
        return JSONResponse(status_code=401, content={"error": "unauthorized"})
    text = q.strip()
    if mode not in MODES or not QUERY_MIN <= len(text) <= QUERY_MAX or not SIZE_MIN <= size <= SIZE_MAX:
        return JSONResponse(status_code=400, content={"error": "bad_request"})
    encoder = _encoder_or_none()
    if mode != "lexical" and encoder is None:
        return JSONResponse(status_code=503, content={"error": "unavailable", "reason": "model"})
    try:
        es = elasticsearch()
        vectors = qdrant()
        ok, reason = _mode_ready(es, vectors, encoder, mode)
        if not ok:
            return JSONResponse(status_code=503, content={"error": "unavailable", "reason": reason})
        rows = search(es, vectors, encoder, text, mode, size)
    except Exception:
        log.warning("search failed mode=%s", mode)
        return JSONResponse(status_code=503, content={"error": "unavailable", "reason": "dependency"})
    log.info("search mode=%s size=%s results=%s", mode, size, len(rows))
    return {"mode": mode, "results": rows}


def _mode_ready(es, vectors, encoder, mode: str) -> tuple[bool, str]:
    if mode == "lexical":
        return _lexical_ready(es)
    if mode == "semantic":
        return _semantic_ready(vectors, encoder)
    return readiness(es, vectors, encoder)


def _semantic_ready(vectors, encoder) -> tuple[bool, str]:
    try:
        count = vectors.count(collection_name="tickets", exact=True).count
        points, _offset = vectors.scroll(collection_name="tickets", limit=1, with_payload=True)
    except Exception:
        return False, "dependency"
    if count < 1 or not points:
        return False, "count_mismatch"
    if points[0].payload.get("model_revision") != encoder.revision:
        return False, "model_mismatch"
    return True, "ready"


def _lexical_ready(es) -> tuple[bool, str]:
    try:
        meta = es.get(index="support_meta", id="build")["_source"]
        count = es.count(index="tickets")["count"]
    except Exception:
        return False, "dependency"
    if count != int(meta.get("ticket_count", -1)):
        return False, "count_mismatch"
    return True, "ready"
