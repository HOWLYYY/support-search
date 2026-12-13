"""Query and document encoders. The lexical path never calls encode."""

from __future__ import annotations

import hashlib
import math
import os
import threading

from support_search.settings import MODEL_DIM, MODEL_NAME, MODEL_REVISION

_lock = threading.Lock()
_model = None


class HashEncoder:
    """Deterministic stand-in for unit and integration tests. Not used for published metrics."""

    revision = "hash-v1"
    dim = MODEL_DIM
    name = "hash-v1"

    def ensure_available(self) -> None:
        """Hash mode has no weight files. Readiness does not pretend otherwise."""

    def encode(self, texts: list[str]) -> list[list[float]]:
        return [_unit(_digest(text)) for text in texts]


class MiniLMEncoder:
    revision = MODEL_REVISION
    dim = MODEL_DIM
    name = MODEL_NAME

    def ensure_available(self) -> None:
        """Load the pinned weights. Constructing this object does not download or open them."""
        _load()

    def encode(self, texts: list[str]) -> list[list[float]]:
        model = _load()
        vectors = model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [vector.tolist() for vector in vectors]


def build_encoder():
    kind = os.environ.get("SUPPORT_ENCODER", "minilm")
    if kind == "hash":
        return HashEncoder()
    if kind == "minilm":
        return MiniLMEncoder()
    raise ValueError(f"unknown encoder {kind}")


def _open_model():
    """Construct the pinned MiniLM. Tests replace this. It does not cache the result."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION, device="cpu")


def _load():
    global _model
    with _lock:
        if _model is None:
            loaded = _open_model()
            width = loaded.get_sentence_embedding_dimension()
            if width != MODEL_DIM:
                raise RuntimeError(f"model dimension {width} != {MODEL_DIM}")
            _model = loaded
        return _model


def _digest(text: str) -> list[float]:
    raw = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    block = raw
    while len(values) < MODEL_DIM:
        for byte in block:
            values.append((byte / 127.5) - 1.0)
            if len(values) == MODEL_DIM:
                break
        block = hashlib.sha256(block).digest()
    return values


def _unit(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0.0:
        return values
    return [value / norm for value in values]
