"""Ready means both indexes carry the same corpus checksum and the process model."""

from __future__ import annotations

from support_search.settings import COLLECTION, META_INDEX, TICKETS_INDEX


def readiness(es, qdrant, encoder) -> tuple[bool, str]:
    try:
        meta = es.get(index=META_INDEX, id="build")["_source"]
        es_count = es.count(index=TICKETS_INDEX)["count"]
        qd_count = qdrant.count(collection_name=COLLECTION, exact=True).count
    except Exception:
        return False, "dependency"
    if meta.get("model_revision") != encoder.revision:
        return False, "model_mismatch"
    expected = int(meta.get("ticket_count", -1))
    if es_count != expected or qd_count != expected or expected < 1:
        return False, "count_mismatch"
    sample = qdrant.scroll(collection_name=COLLECTION, limit=1, with_payload=True)[0]
    if not sample or sample[0].payload.get("corpus_sha256") != meta.get("corpus_sha256"):
        return False, "checksum_mismatch"
    return True, "ready"
