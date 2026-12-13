"""Build both indexes, then publish the checksum. A crash before that leaves /ready false."""

from __future__ import annotations

import os
import sys

from elasticsearch.helpers import bulk
from qdrant_client.http.models import Distance, PointStruct, VectorParams

from support_search.corpus import corpus_sha256, load_tickets, search_text
from support_search.encoder import build_encoder
from support_search.search import document_for
from support_search.settings import COLLECTION, META_INDEX, MODEL_DIM, TICKETS_INDEX
from support_search.stores import elasticsearch, point_id, qdrant

ANALYSIS = {
    "analyzer": {
        "ticket_text": {"tokenizer": "ticket_tokens", "filter": ["lowercase"]},
    },
    "tokenizer": {
        "ticket_tokens": {
            "type": "pattern",
            "pattern": "[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",
            "group": 0,
        }
    },
}

MAPPINGS = {
    "dynamic": "strict",
    "properties": {
        "ticket_id": {"type": "keyword"},
        "category": {"type": "keyword"},
        "title": {"type": "text", "analyzer": "ticket_text"},
        "body": {"type": "text", "analyzer": "ticket_text"},
        "resolution": {"type": "text", "index": False},
        "corpus_sha256": {"type": "keyword"},
        "model_revision": {"type": "keyword"},
    },
}


def _collection_exists(vectors, name: str) -> bool:
    found = vectors.get_collections().collections
    return any(item.name == name for item in found)


def ensure_reader(es) -> None:
    reader_password = os.environ.get("SUPPORT_READER_PASSWORD", "")
    if os.environ.get("ELASTICSEARCH_USER") != "elastic" or not reader_password:
        return
    es.security.put_role(
        name="support_reader",
        indices=[{"names": [TICKETS_INDEX, META_INDEX], "privileges": ["read"]}],
    )
    es.security.put_user(
        username="support_reader",
        password=reader_password,
        roles=["support_reader"],
        refresh="wait_for",
    )


def index_all() -> None:
    tickets = load_tickets()
    digest = corpus_sha256(tickets)
    encoder = build_encoder()
    es = elasticsearch()
    vectors = qdrant()
    ensure_reader(es)
    if es.indices.exists(index=META_INDEX):
        es.indices.delete(index=META_INDEX)
    if es.indices.exists(index=TICKETS_INDEX):
        es.indices.delete(index=TICKETS_INDEX)
    es.indices.create(index=TICKETS_INDEX, settings={"analysis": ANALYSIS}, mappings=MAPPINGS)
    actions = []
    points = []
    texts = [search_text(ticket) for ticket in tickets]
    encoded = encoder.encode(texts)
    if encoded and len(encoded[0]) != MODEL_DIM:
        raise RuntimeError("encoder width does not match the collection")
    for ticket, vector in zip(tickets, encoded):
        body = document_for(ticket, digest, encoder.revision)
        actions.append({"_index": TICKETS_INDEX, "_id": ticket["id"], "_source": body})
        points.append(PointStruct(
            id=point_id(ticket["id"]),
            vector=vector,
            payload={
                "ticket_id": ticket["id"],
                "title": ticket["title"],
                "body": ticket["body"],
                "resolution": ticket["resolution"],
                "category": ticket["category"],
                "corpus_sha256": digest,
                "model_revision": encoder.revision,
            },
        ))
    bulk(es, actions, refresh="wait_for")
    if _collection_exists(vectors, COLLECTION):
        vectors.delete_collection(COLLECTION)
    vectors.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=MODEL_DIM, distance=Distance.COSINE),
    )
    vectors.upsert(collection_name=COLLECTION, points=points, wait=True)
    es_count = es.count(index=TICKETS_INDEX)["count"]
    qd_count = vectors.count(collection_name=COLLECTION, exact=True).count
    if es_count != len(tickets) or qd_count != len(tickets):
        print(f"index incomplete es={es_count} qdrant={qd_count} expected={len(tickets)}", file=sys.stderr)
        sys.exit(1)
    es.index(
        index=META_INDEX,
        id="build",
        document={
            "corpus_sha256": digest,
            "model_revision": encoder.revision,
            "model_name": encoder.name,
            "ticket_count": len(tickets),
        },
        refresh="wait_for",
    )
    print(f"indexed {len(tickets)} tickets sha={digest[:12]} model={encoder.revision}")


if __name__ == "__main__":
    index_all()
