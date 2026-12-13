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

20 test queries, graded with the corpus. Gain is `2^grade - 1`. Discount is `log2(rank+1)`. Unjudged tickets count as 0. Recall and MRR treat grades 2 and 3 as relevant. Parameters were chosen on the dev split only: 50 candidates, RRF `k=30`, title boost 1. The same grid did not see the test split. The 186 tickets, the labels, and `data/params.json` were all added in the first commit, `b0e7af9`. There is no earlier commit that freezes the evaluation set before those parameters. The dev-only note in that file cannot be checked from git history.

| Mode | nDCG@10 | Recall@5 | MRR@10 |
| --- | ---: | ---: | ---: |
| Lexical | 0.911 | 0.875 | 1.000 |
| Semantic | 0.894 | 0.850 | 0.958 |
| Hybrid | 0.913 | 0.900 | 0.975 |

Hybrid against lexical on nDCG@10: 9 wins, 8 ties, 3 losses. Passing CI does not depend on hybrid winning.

T20 keeps grade 2 on T-SET-13. That ticket is a payout file rejected before transmission because the BIC was empty. The query is an IBAN checksum failure. Nothing left the account in either case, and the operator still corrects one bank identifier and sends a single file, but the merchant is not asked to re-enter the IBAN, so it is not grade 3. The grade was not lowered to 1. Lexical does not rank T-SET-13 in its top 10, so a grade of 2 penalizes that miss; hybrid ranks the ticket 5th. Recomputing this saved test ranking with that one grade set to 1 gives nDCG@10 lexical 0.9172, semantic 0.8965, and hybrid 0.9156. Lexical Recall@5 moves from 0.875 to 0.900. The win count stays 9, 8, and 3.

On this Apple M2 with 16 GiB, the measurement script and the API were two processes on the same machine, both Python 3.13.18. `/health` reported the encoder was not loaded, so `cold_start_ms` and `first_request_ms` are the same hybrid request: 5871.3 ms. That request is not in the percentiles. After 30 warmup requests: p50 37.4 ms, p95 57.5 ms across 200 semantic and hybrid requests at concurrency 1. Model files were already on disk. Corpus size 186. `client` and `server` in `data/latency.json` match because both processes ran on this machine. Details are in `data/latency.json` and `data/benchmark.json`, which the demo page uses.

## Run

Python 3.11 or newer. Elasticsearch 8.17.4 and Qdrant 1.13.6. In Compose the stores stay on the internal network, the API publishes `127.0.0.1:8082`, and the process runs as uid 999. The first start downloads `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (Apache-2.0, 384 dimensions, about 90 MB of weights). Budget roughly 2 GB of RAM. This machine did not need a global `vm.max_map_count` change.

This machine has no `python3.11`. The measurements below used Python 3.13.18. CI and the Docker image use Python 3.11. The package is not installed on `sys.path` by default. `python scripts/probe_query.py` without `PYTHONPATH=src` raises `ModuleNotFoundError: No module named 'support_search'`.

### Tests without the model

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install fastapi==0.115.6 uvicorn==0.34.0 elasticsearch==8.17.2 qdrant-client==1.13.3 httpx==0.28.1 pytest==8.3.4
pytest -q -m "not integration"
```

That selection does not start Docker and does not download MiniLM or PyTorch. Do not preinstall `torch==2.5.1+cpu`. The model commands use `pip install -r requirements.txt`, which on this machine resolved torch 2.15.0 and sentence-transformers 3.4.1. Integration tests need the stores and still use the hash encoder.

```bash
docker run -d --name support-search-elasticsearch \
  -p 127.0.0.1:9200:9200 \
  -e discovery.type=single-node \
  -e xpack.security.enabled=false \
  -e ES_JAVA_OPTS="-Xms512m -Xmx512m" \
  -e ingest.geoip.downloader.enabled=false \
  docker.elastic.co/elasticsearch/elasticsearch:8.17.4
docker run -d --name support-search-qdrant \
  -p 127.0.0.1:6333:6333 \
  qdrant/qdrant:v1.13.6
until curl -sf "http://127.0.0.1:9200/_cluster/health" >/dev/null; do sleep 2; done
export ELASTICSEARCH_URL="http://127.0.0.1:9200"
export QDRANT_URL="http://127.0.0.1:6333"
export SUPPORT_ENCODER="hash"
export SUPPORT_API_KEY="test-key"
pytest -q
```

These two containers publish ports and turn Elasticsearch security off, which is the CI shape. They are not the Compose stack. Remove only these names when you are done: `docker rm -f support-search-elasticsearch support-search-qdrant`.

### Benchmark, probe, negatives, and typos

Install the model stack in the same virtualenv, switch the encoder to MiniLM, and rebuild the indexes. A hash index is refused by the benchmark because the model revision does not match. The first load downloads the weights unless `HF_HOME` already contains revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.

```bash
pip install -r requirements.txt
export ELASTICSEARCH_URL="http://127.0.0.1:9200"
export QDRANT_URL="http://127.0.0.1:6333"
export SUPPORT_ENCODER="minilm"
export HF_HOME="$PWD/.hf"
export SENTENCE_TRANSFORMERS_HOME="$PWD/.hf"
PYTHONPATH=src python -m support_search.index_cmd
PYTHONPATH=src python scripts/probe_query.py
PYTHONPATH=src python -m support_search.eval_cmd all
PYTHONPATH=src python scripts/check_negatives.py
PYTHONPATH=src python scripts/check_typos.py
```

`eval_cmd all` rewrites `data/benchmark.json` for the dev and test splits. It reads grades from `data/queries.json` only. `data/typo_probes.json` is not scored. Copying a typo into the graded file would change the published comparison, so these probes stay separate.

`check_negatives.py` runs N01–N04 at size 5. Search has no abstention threshold and no refusal class. Each mode returns five nearest tickets. Those tickets do not answer the question. The script exits non-zero if any mode returns a shorter list. With the hash encoder and with MiniLM, all four queries returned five hits in lexical, semantic, and hybrid search.

`check_typos.py` runs Y01 (`DOC-4421`), Y02 (misspelled T20 wording), and Y03 (misspelled passport wording). There is no spelling correction. The graded 50 queries contain no deliberate typos, so the table above does not measure typo robustness. On the MiniLM index from this checkout, Y01 had an empty lexical list because that token is not in the corpus. Semantic and hybrid still returned five tickets and both ranked the DOC-4412 ticket first. Y02 ranked the checksum ticket first in all three modes. Y03 did not: lexical's first hit was the expired-passport ticket, and semantic and hybrid started with the selfie mismatch, with the cropped-passport ticket second.

Latency uses a running API. The script does not import the package. It reads `/health` before any search. `/health` does not load MiniLM. The response reports the API process's platform, Python, CPU, and RAM, and whether that process has loaded the encoder. `/ready` does load MiniLM. A hybrid search after `/ready` is not a cold start.

`first_request_ms` is always the script's first hybrid search. `cold_start_ms` is that same search only when `/health` reported `encoder_loaded: false`. If the encoder is already loaded, `cold_start_ms` is null. Percentiles exclude that first search. The script then sends 30 warmup requests and 200 measured semantic and hybrid requests at concurrency 1, and writes `data/latency.json`.

`client` is the process running `scripts/latency.py`. `server` is copied from `/health` on the API process. The commands above start those as two processes on one machine, so the blocks match when both use the same Python. When the API is the Compose container, `server` is Linux and Python 3.11.11 even if the script is running on macOS with another Python.

Reproduce the cold-start number by starting a fresh API process and not calling `/ready` first. The indexes must already match this checkout. Weights may already be on disk; the cold start is still the first load inside that process.

```bash
export ELASTICSEARCH_URL="http://127.0.0.1:9200"
export QDRANT_URL="http://127.0.0.1:6333"
export SUPPORT_ENCODER="minilm"
export HF_HOME="$PWD/.hf"
export SENTENCE_TRANSFORMERS_HOME="$PWD/.hf"
export SUPPORT_API_KEY="the key the API process was given"
export SEARCH_BASE="http://127.0.0.1:8082"
PYTHONPATH=src python -m uvicorn support_search.api:app --host 127.0.0.1 --port 8082 --no-access-log
```

In another shell, with the same `SEARCH_BASE` and `SUPPORT_API_KEY`:

```bash
python scripts/latency.py
```

Against Compose, point `SEARCH_BASE` at the published port and use the Compose `SUPPORT_API_KEY`. Skip the `/ready` wait below when you want `cold_start_ms`. If `/ready` already returned 200, run the script anyway: it leaves `cold_start_ms` null and still records `server` from the container, not from the client.

### Compose

`docker compose up --build` stays in the foreground, so a `curl` typed after it in the same shell does not run until Compose is stopped. Start detached, then wait until `/ready` returns 200 before the sample query below. That wait loads MiniLM. It is the right check for the sample query and the wrong step before a cold-start measurement. The latency section above says how to leave the encoder unloaded, and how the script records the API runtime separately from the machine running the script. The first start can take several minutes while the model downloads into the `hf` volume.

```bash
export ELASTIC_PASSWORD="$(openssl rand -hex 24)"
export SUPPORT_READER_PASSWORD="$(openssl rand -hex 24)"
export QDRANT_API_KEY="$(openssl rand -hex 24)"
export QDRANT_READ_KEY="$(openssl rand -hex 24)"
export SUPPORT_API_KEY="$(openssl rand -hex 24)"
docker compose up --build -d
ready=""
tries=0
while [ "$tries" -lt 60 ]; do
  if ready="$(curl -sf "http://127.0.0.1:8082/ready")"; then
    break
  fi
  tries=$((tries + 1))
  sleep 5
done
printf '%s\n' "$ready"
curl -sS -H "X-API-Key: $SUPPORT_API_KEY" --get --data-urlencode "q=DOC-4412" --data-urlencode "mode=lexical" --data-urlencode "size=1" "http://127.0.0.1:8082/search"
```

A lexical response from that command on this checkout:

```json
{"mode":"lexical","results":[{"ticket_id":"T-KYC-01","title":"Identity document rejected with DOC-4412","snippet":"The verification service returned DOC-4412 because the passport photo is cropped and the machine-readable line is missing. The rest of the application is complete.","resolution":"Ask for a new photo of the entire passport page, including the machine-readable line. DOC-4412 does not mean the document is expired.","score":5.622524,"ranks":{"lexical":1}}]}
```

The `score` is BM25. Do not compare it with a cosine or an RRF sum. `size=5` returns the same fields with a longer list.

Reindex the same corpus without duplicating ids:

```bash
docker compose run --rm indexer
```

Stop this Compose project without deleting the model volume:

```bash
docker compose down
```

The indexer uses the Elasticsearch admin password and the Qdrant write key. The API process receives only the reader password, the Qdrant read-only key, and `SUPPORT_API_KEY`. If indexing stops halfway, the checksum document is missing and `/ready` stays 503. `/ready` also stays 503 when the indexed checksum or model revision does not match this checkout, even if both stores still hold the same number of tickets. Lexical search does not wait for Qdrant, and semantic search does not wait for Elasticsearch. Hybrid waits for both and will not return one branch as if it were the fusion. `/health` only means the process is up. It also reports that process's platform, Python, CPU, RAM, and `encoder_loaded`. It does not load MiniLM.

`q` is trimmed to 1..300 characters. `size` is an integer from 1 to 20. `mode` is `lexical`, `semantic`, or `hybrid`. A missing or wrong key is 401. A bad parameter is 400 `{"error":"bad_request"}`. A valid query with no lexical hit can still return semantic neighbors. `/ready` is 503 when the MiniLM weights cannot be loaded, including when semantic and hybrid would also return 503. A failed load is remembered for 30 seconds so the process does not retry on every request. After that interval, `/ready`, semantic, and hybrid try again without a process restart. Lexical search does not load the encoder, so a lexical query can still succeed while the model is unavailable. `/ready` is not a signal that only one mode works. OpenAPI is at `http://127.0.0.1:8082/docs`.

Local limits: one node, no TLS, passwords in the Compose environment, exact vector search on CPU. Do not expose the stores.

## Tests

Fast tests and the Elasticsearch/Qdrant integration tests use a deterministic hash encoder. They do not download the model. The commands are in the section above. CI runs `pytest -q` with `SUPPORT_ENCODER=hash` and with Elasticsearch 8.17.4 and Qdrant 1.13.6 on localhost.

The manual workflow `smoke` and `PYTHONPATH=src python scripts/probe_query.py` load the real MiniLM revision. Published metrics above come from that model, not from the hash encoder. `PYTHONPATH=src python scripts/export_demo.py` rewrites `docs/results.json` from `data/benchmark.json`, `data/latency.json`, and `data/queries.json`. It checks those hashes and does not run a search. `PYTHONPATH=src python scripts/export_review.py` rewrites `data/review.md` from `data/queries.json`.

## Why search the whole collection

A paraphrase often shares no rare words with the useful ticket, so a filter that keeps only BM25 hits would hide it. Searching the whole vector collection is what gives that ticket a chance. On this corpus the small English model still misses some of those paraphrases, which is the D01 example.

The grades are synthetic, sparse, and unreviewed. Unjudged tickets count as zero, so a good ticket that was never labeled cannot help the score. The benchmark reads `data/queries.json` only. `data/review.md` is a reading copy generated from that file. Editing `review.md` does not change any score. Change the grade in `data/queries.json`, regenerate the copy, and rerun `PYTHONPATH=src python -m support_search.eval_cmd all`. Do not read the table as a production quality number.
