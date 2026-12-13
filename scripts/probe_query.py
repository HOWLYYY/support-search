"""Show that a new query is embedded and that Qdrant ranks the corpus. Not a canned answer."""

import os

os.environ.setdefault("SUPPORT_ENCODER", "minilm")

from support_search.encoder import build_encoder
from support_search.index_cmd import index_all
from support_search.search import search
from support_search.stores import elasticsearch, qdrant

QUERY = "The transfer says completed but my shop hasn't received anything"
NEW_QUERY = "Lost authenticator following smartphone upgrade"
CODE = "DOC-4412"


def main() -> None:
    encoder = build_encoder()
    if encoder.name != "sentence-transformers/all-MiniLM-L6-v2":
        raise SystemExit("probe must use the real MiniLM encoder")
    index_all()
    vector = encoder.encode([NEW_QUERY])[0]
    norm = sum(value * value for value in vector) ** 0.5
    print(f"vector_dim={len(vector)} norm={norm:.4f} revision={encoder.revision}")
    if len(vector) != 384 or abs(norm - 1.0) > 1e-3:
        raise SystemExit("query vector was not a normalized 384-d embedding")
    es = elasticsearch()
    vectors = qdrant()
    paraphrase = search(es, vectors, encoder, NEW_QUERY, "hybrid", 5)
    print("new query", NEW_QUERY, [(row["ticket_id"], row["ranks"]) for row in paraphrase])
    if not any(row["ticket_id"] == "T-ACC-03" and set(row["ranks"]) == {"semantic"} for row in paraphrase):
        raise SystemExit("missing semantic-only result for the replacement phone")
    lexical = search(es, vectors, encoder, CODE, "lexical", 3)
    semantic = search(es, vectors, encoder, QUERY, "semantic", 3)
    hybrid = search(es, vectors, encoder, QUERY, "hybrid", 3)
    print("lexical", [(row["ticket_id"], row["score"]) for row in lexical])
    print("semantic", [(row["ticket_id"], row["score"], row["ranks"]) for row in semantic])
    print("hybrid", [(row["ticket_id"], row["score"], row["ranks"]) for row in hybrid])
    if not lexical or lexical[0]["ticket_id"] != "T-KYC-01":
        raise SystemExit("BM25 did not put DOC-4412 first")
    if not semantic:
        raise SystemExit("semantic search returned nothing for a new query")
    holiday = [row["ticket_id"] for row in semantic].index("T-SET-01") + 1 if any(
        row["ticket_id"] == "T-SET-01" for row in semantic
    ) else "miss"
    print(f"holiday_ticket_in_semantic_top3={holiday}")


if __name__ == "__main__":
    main()
