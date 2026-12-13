"""HTTP search. Access logs are off so the query string is not written."""

from __future__ import annotations

import logging
import os
import secrets

from fastapi import FastAPI, Query, Request, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from support_search.encoder import build_encoder
from support_search.ready import lexical_ready as _lexical_ready
from support_search.ready import readiness, semantic_ready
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
api_key = APIKeyHeader(name="X-API-Key", auto_error=False, description="Local SUPPORT_API_KEY value.")
unavailable = {
    "description": "Required service or compatible index unavailable.",
    "content": {"application/json": {"example": {"error": "unavailable", "reason": "dependency"}}},
}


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
            candidate = build_encoder()
            # MiniLMEncoder() succeeds with no cache. Weights are opened only here.
            candidate.ensure_available()
            _encoder = candidate
        except Exception:
            log.warning("encoder unavailable")
            _encoder = False
    return _encoder if _encoder is not False else None


def _key_ok(header: str | None) -> bool:
    expected = os.environ.get("SUPPORT_API_KEY", "")
    if not expected or header is None:
        return False
    return secrets.compare_digest(header.encode(), expected.encode())


@app.exception_handler(RequestValidationError)
async def bad_validation(request: Request, _exc: RequestValidationError):
    if not _key_ok(request.headers.get("X-API-Key")):
        return JSONResponse(status_code=401, content={"error": "unauthorized"})
    return JSONResponse(status_code=400, content={"error": "bad_request"})


@app.get("/health", summary="Process is up. It does not mean search is ready.")
def health():
    return {"status": "up"}


@app.get(
    "/ready",
    summary="Indexes match this checkout and the configured encoder can load.",
    responses={503: unavailable},
)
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


@app.get(
    "/search",
    response_model=SearchResponse,
    summary="Search synthetic tickets.",
    responses={
        200: {"content": {"application/json": {"example": {
            "mode": "lexical",
            "results": [{
                "ticket_id": "T-KYC-01",
                "title": "Identity document rejected with DOC-4412",
                "snippet": "The verification service returned DOC-4412 because the passport photo is cropped "
                           "and the machine-readable line is missing. The rest of the application is complete.",
                "resolution": "Ask for a new photo of the entire passport page, including the machine-readable "
                              "line. DOC-4412 does not mean the document is expired.",
                "score": 5.622524,
                "ranks": {"lexical": 1},
            }],
        }}}},
        400: {"description": "Invalid query, mode or size.",
              "content": {"application/json": {"example": {"error": "bad_request"}}}},
        401: {"description": "Missing or incorrect API key.",
              "content": {"application/json": {"example": {"error": "unauthorized"}}}},
        "4XX": {"description": "Client error. Parameter validation returns 400."},
        503: unavailable,
    },
)
def search_tickets(
    request: Request,
    q: str = Query(description="Plain text, trimmed length 1..300. Not Elasticsearch syntax.", examples=["DOC-4412"]),
    mode: str = Query(default="hybrid", description="lexical (BM25), semantic (cosine), or hybrid (RRF).", examples=["lexical"]),
    size: int = Query(default=5, ge=SIZE_MIN, le=SIZE_MAX, examples=[1], description="Maximum number of results."),
    x_api_key: str | None = Security(api_key),
):
    if not _key_ok(x_api_key):
        return JSONResponse(status_code=401, content={"error": "unauthorized"})
    text = q.strip()
    if mode not in MODES or not QUERY_MIN <= len(text) <= QUERY_MAX or not request.query_params.get("size", "5").isdecimal():
        return JSONResponse(status_code=400, content={"error": "bad_request"})
    encoder = None if mode == "lexical" else _encoder_or_none()
    if mode != "lexical" and encoder is None:
        return JSONResponse(status_code=503, content={"error": "unavailable", "reason": "model"})
    try:
        es = None if mode == "semantic" else elasticsearch()
        vectors = None if mode == "lexical" else qdrant()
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
        return semantic_ready(vectors, encoder.revision)
    return readiness(es, vectors, encoder)
