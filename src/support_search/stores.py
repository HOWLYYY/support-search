"""Elasticsearch and Qdrant clients. Timeouts stay short so a dead dependency becomes 503."""

from __future__ import annotations

import os
import uuid

from elasticsearch import Elasticsearch
from qdrant_client import QdrantClient

from support_search.settings import COLLECTION, REQUEST_TIMEOUT_SECONDS

NAMESPACE = uuid.UUID("6f9c2e1a-4b7d-4e1a-9c3f-8a1d5e7b2c40")


def point_id(ticket_id: str) -> str:
    return str(uuid.uuid5(NAMESPACE, ticket_id))


def elasticsearch() -> Elasticsearch:
    url = os.environ.get("ELASTICSEARCH_URL", "http://elasticsearch:9200")
    user = os.environ.get("ELASTICSEARCH_USER", "")
    password = os.environ.get("ELASTICSEARCH_PASSWORD", "")
    kwargs = {"request_timeout": REQUEST_TIMEOUT_SECONDS}
    if user:
        kwargs["basic_auth"] = (user, password)
    return Elasticsearch(url, **kwargs)


def qdrant() -> QdrantClient:
    url = os.environ.get("QDRANT_URL", "http://qdrant:6333")
    key = os.environ.get("QDRANT_API_KEY", "")
    kwargs = {"url": url, "timeout": REQUEST_TIMEOUT_SECONDS, "check_compatibility": False}
    if key:
        kwargs["api_key"] = key
    return QdrantClient(**kwargs)
