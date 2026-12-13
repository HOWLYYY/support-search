"""Ready means both indexes carry the same corpus checksum and the process model."""

from __future__ import annotations

from elasticsearch import Elasticsearch
from qdrant_client import QdrantClient, models

from support_search.corpus import corpus_sha256, load_tickets
from support_search.encoder import HashEncoder, MiniLMEncoder
from support_search.settings import COLLECTION, META_INDEX, TICKETS_INDEX


def lexical_ready(es: Elasticsearch, revision: str | None = None) -> tuple[bool, str]:
    tickets = load_tickets()
    digest = corpus_sha256(tickets)
    meta = es.get(index=META_INDEX, id="build")["_source"]
    if meta.get("corpus_sha256") != digest:
        return False, "checksum_mismatch"
    if revision is not None and meta.get("model_revision") != revision:
        return False, "model_mismatch"
    if meta.get("ticket_count") != len(tickets) or es.count(index=TICKETS_INDEX)["count"] != len(tickets):
        return False, "count_mismatch"
    filters = [{"term": {"corpus_sha256": digest}}, {"term": {"model_revision": meta["model_revision"]}}]
    if es.count(index=TICKETS_INDEX, query={"bool": {"filter": filters}})["count"] != len(tickets):
        return False, "checksum_mismatch"
    return True, "ready"


def semantic_ready(vectors: QdrantClient, revision: str) -> tuple[bool, str]:
    tickets = load_tickets()
    if vectors.count(collection_name=COLLECTION, exact=True).count != len(tickets):
        return False, "count_mismatch"
    current = models.Filter(must=[
        models.FieldCondition(key="corpus_sha256", match=models.MatchValue(value=corpus_sha256(tickets))),
        models.FieldCondition(key="model_revision", match=models.MatchValue(value=revision)),
    ])
    if vectors.count(collection_name=COLLECTION, count_filter=current, exact=True).count != len(tickets):
        return False, "version_mismatch"
    return True, "ready"


def readiness(
    es: Elasticsearch, qdrant: QdrantClient, encoder: HashEncoder | MiniLMEncoder
) -> tuple[bool, str]:
    ok, reason = lexical_ready(es, encoder.revision)
    if not ok:
        return False, reason
    return semantic_ready(qdrant, encoder.revision)
