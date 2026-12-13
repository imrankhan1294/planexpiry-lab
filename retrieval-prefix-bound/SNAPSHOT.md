# Exact top-k for which generation?

The bounded scorer in this directory is exact for its fully enumerated, fixed candidate set. That guarantee does not transfer to a live vector store if its candidate list, bounds, and original vectors come from different generations.

| One-dimensional query [1] | Generation g0 | Generation g1 |
| --- | --- | --- |
| Document 0 | [20] | [20] |
| Document 1 | [1] | [100] |

Using g0 bounds to decide which g1 originals to fetch returns document 0, with an original-read trace of [0]. Exhaustive scoring of g1 returns document 1. Checking only the fetched rows cannot establish freshness for a skipped row. Insertion into a newer candidate list gives the same blind spot.

A complete immutable generation binds membership, reconstruction/residual metadata, and authoritative vectors. The example returns the generation with a pinned result, and holds rather than substituting an old snapshot when the caller requests the latest named generation and it is unavailable. “Latest” here is resolved once per request, not guaranteed at response time.

Run with Node.js 20 or later:
```sh
node --test retrieval-prefix-bound/snapshot_topk.test.mjs
node retrieval-prefix-bound/quantized_topk.mjs --test
```

Eight synthetic cases cover stable inputs, updates, insertion, deletion, ties, an unavailable snapshot, and refusing stale fallback. These are fixed in-memory examples, not a distributed consistency test, live vector-store benchmark, or latency result. A database point-in-time API can pin data within that system; it does not by itself pin external vectors or restore missing upstream candidates.

## Seeded replay: quiet changes vs. a missed winner

Run `node retrieval-prefix-bound/snapshot_replay.mjs`. Seed 192874; two constructed regimes of 128 queries each, 64 rows and 12 integer dimensions per query, ordered top five. An independent exhaustive loop scores every row and sorts by exact score then row ID. Both matched-generation scans use the same scorer as the mixed baseline; only the generation of its bounds changes.

| Synthetic change | Old bounds / new vectors vs. new oracle | Matched new generation vs. new oracle | Pinned old generation vs. old oracle |
| --- | ---: | ---: | ---: |
| One small coordinate change | 128/128 | 128/128 | 128/128 |
| Promote the previous lowest-ranked row | 0/128 | 128/128 | 128/128 |

The second regime deliberately stresses the weakest stale bound; 0/128 is a counterexample rate under that design, not an estimate for live traffic. Original-vector reads, mixed vs. matched new: 2,148 vs. 2,150 in the first regime and 2,191 vs. 2,011 in the second. Those counts exclude building both sets of metadata and do not measure latency. An old snapshot remains an old answer even when it is exact.

Related work: [Exact Adaptive Hybrid Retrieval](https://arxiv.org/abs/2608.07152) studies exact ranking without fixed channel-depth cutoffs, a different problem. [Elasticsearch's point-in-time API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-open-point-in-time) illustrates pinning an index view; this experiment does not test Elasticsearch or claim its API binds off-index vector fetches.
