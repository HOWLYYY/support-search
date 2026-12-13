# Support search

[![verify](https://github.com/HOWLYYY/support-search/actions/workflows/verify.yml/badge.svg)](https://github.com/HOWLYYY/support-search/actions/workflows/verify.yml)

A support agent types a sentence and needs a solved ticket in a few seconds. Sometimes the useful ticket uses different words. Sometimes the only thing that matters is an exact error code.

This is an independent experiment on synthetic tickets. It is not a production help desk and it does not contain employer data. The labels were written with the corpus. A support agent has not reviewed them. [Saved comparison](https://howlyyy.github.io/support-search/) shows one real run. It does not search live text.

## What the three modes return

Query: “The transfer says completed but my shop hasn't received anything”. The useful ticket is “Merchant settlement delayed by bank holiday”. None of the modes return it. Lexical has almost no shared words. Semantic, using `all-MiniLM-L6-v2`, stays on refunds and duplicate charges. Hybrid follows that semantic rank. nDCG@10 is 0 for every mode.

A closer sentence, “Payout marked settled on Friday and the balance still has not moved after a long weekend”, puts that same holiday ticket first for lexical and for hybrid. Semantic ranks it second, behind a payout held for a mismatched account name.

Hybrid is not always safer. On the held-out query “New merchant payout is missing ten percent”, lexical leads with the rolling-reserve ticket. Semantic prefers a payout split 70/30 across two accounts, and fusion follows semantic, so the useful ticket drops to second. On “Payout was not transmitted because the IBAN checksum failed”, semantic and hybrid keep the checksum ticket first and drop a noisy lexical neighbor.

```mermaid
flowchart LR
  q[Query text] --> b[BM25 on title and body]
  q --> e[MiniLM encodes the query]
  e --> v[Cosine search over the whole collection]
  b --> r[Reciprocal rank fusion]
  v --> r
  r --> top[Top results]
```

Lexical does not call the encoder. An empty lexical list does not block the semantic list. Fusion adds `1/(30+rank)` for each branch that found the ticket, with ranks starting at 1, and breaks ties by ticket id. BM25 and cosine are not added together. A BM25 number, a cosine, and an RRF sum are different units.

## Held-out result

20 test queries, graded with the corpus. Gain is `2^grade - 1`. Discount is `log2(rank+1)`. Unjudged tickets count as 0. Recall and MRR treat grades 2 and 3 as relevant. Parameters were chosen on the dev split only: 50 candidates, RRF `k=30`, title boost 1. The same grid did not see the test split.

| Mode | nDCG@10 | Recall@5 | MRR@10 |
| --- | ---: | ---: | ---: |
| Lexical | 0.911 | 0.875 | 1.000 |
| Semantic | 0.894 | 0.850 | 0.958 |
| Hybrid | 0.913 | 0.900 | 0.975 |

Hybrid against lexical on nDCG@10: 9 wins, 8 ties, 3 losses. Passing CI does not depend on hybrid winning.

On this Apple M2 with 16 GiB, one local API process (Python 3.13.18), after 30 warmup requests: p50 27.9 ms, p95 33.4 ms across 200 semantic and hybrid requests at concurrency 1. The first request took 3556.8 ms and is not in those percentiles. Model files were already on disk. Corpus size 186. Details are in `data/latency.json` and `data/benchmark.json`, which the demo page uses.

## Run

Python 3.11 in Docker. Elasticsearch 8.17.4 and Qdrant 1.13.6 stay on the Compose network. The API publishes `127.0.0.1:8082` and runs as uid 999. The first start downloads `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (Apache-2.0, 384 dimensions, about 90 MB of weights). Budget roughly 2 GB of RAM. This machine did not need a global `vm.max_map_count` change.

```bash
export ELASTIC_PASSWORD="$(openssl rand -hex 24)"
export SUPPORT_READER_PASSWORD="$(openssl rand -hex 24)"
export QDRANT_API_KEY="$(openssl rand -hex 24)"
export QDRANT_READ_KEY="$(openssl rand -hex 24)"
export SUPPORT_API_KEY="$(openssl rand -hex 24)"
docker compose up --build
curl -s -H "X-API-Key: $SUPPORT_API_KEY" --get --data-urlencode "q=DOC-4412" --data-urlencode "mode=lexical" --data-urlencode "size=5" "http://127.0.0.1:8082/search"
```

Reindex the same corpus without duplicating ids:

```bash
docker compose run --rm indexer
```

The indexer uses the Elasticsearch admin password and the Qdrant write key. The API process receives only the reader password, the Qdrant read-only key, and `SUPPORT_API_KEY`. If indexing stops halfway, the checksum document is missing and `/ready` stays 503. `/ready` also stays 503 when the indexed checksum or model revision does not match this checkout, even if both stores still hold the same number of tickets. Lexical search does not wait for Qdrant, and semantic search does not wait for Elasticsearch. Hybrid waits for both and will not return one branch as if it were the fusion. `/health` only means the process is up.

`q` is trimmed to 1..300 characters. `size` is an integer from 1 to 20. `mode` is `lexical`, `semantic`, or `hybrid`. A missing or wrong key is 401. A bad parameter is 400 `{"error":"bad_request"}`. A valid query with no lexical hit can still return semantic neighbors. OpenAPI is at `http://127.0.0.1:8082/docs`.

Local limits: one node, no TLS, passwords in the Compose environment, exact vector search on CPU. Do not expose the stores.

## Tests

Fast tests and the Elasticsearch/Qdrant integration tests use a deterministic hash encoder. They do not download the model.

```bash
pytest -q
```

The manual workflow `smoke` and `python scripts/probe_query.py` load the real MiniLM revision. Published metrics above come from that model, not from the hash encoder. `python scripts/export_demo.py` rewrites `docs/results.json` from `data/benchmark.json`, `data/latency.json`, and `data/queries.json`. It checks those hashes and does not run a search.

## Why search the whole collection

A paraphrase often shares no rare words with the useful ticket, so a filter that keeps only BM25 hits would hide it. Searching the whole vector collection is what gives that ticket a chance. On this corpus the small English model still misses some of those paraphrases, which is the D01 example.

The grades are synthetic, sparse, and unreviewed. Unjudged tickets count as zero, so a good ticket that was never labeled cannot help the score. `data/review.md` is the file to correct. Do not read the table as a production quality number.
