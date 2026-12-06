# As-of retrieval replay

A search assistant gets a familiar question: “What was the applicable deadline on this date, based on what we knew then?” The most similar document may be old, and the newest bulletin might not have taken effect. This replay measures when document selection alone causes a wrong answer, before a language model sees the evidence.

The experiment follows the temporal retrieval problem in [TimelyRAG (Findings of EMNLP 2026)](https://aclanthology.org/2026.findings-emnlp.398/) and the recent [TempoRAG preprint](https://arxiv.org/abs/2611.39979). It does not reproduce either paper or use their data or models. Here, the target is a known structured value, not generated prose.

## Run

Node.js 18+; no packages, API keys or downloads.

```sh
cd research/as-of-retrieval
node replay.cjs --self-test
node replay.cjs > benchmark.local.json
cmp benchmark.json benchmark.local.json
```

Each document has separate **first observed** and **effective** dates, a scope key and an end date. All methods honor the knowledge cutoff, so none accidentally gets to read later arrivals. The experiment compares BM25 top-one, newest observed in scope, BM25 followed by scope/date filtering, scope/date filtering before BM25 selection, and a structured lookup that spends its budget on the most recent effective-date group. That last method abstains rather than look at only part of a tied group. The other filtered methods abstain on conflicts they actually see.

There are 140 development fixtures and 140 held-out fixtures in different toy domains (campus and benefits). They share seven scenario templates; the holdout changes domains and wording, not data-generating mechanisms. No parameters were fit on either split. Ten instances per template vary date offsets and number of distractors; those are deterministic fixture counts, not independent samples. A wrong answer and an unnecessary abstention are counted separately. A correct abstention is included in correct decisions.

## Held-out results at a three-document context budget

| Selection policy | Correct / 140 | Wrong answers | Documents selected in total |
| --- | ---: | ---: | ---: |
| BM25 top-one | 60 | 80 | 140 |
| Newest observation in scope | 60 | 80 | 140 |
| BM25 top three, then filter | 92 | 48 | 380 |
| Filter, then select BM25 top three | 120 | 20 | 180 |
| Most recent effective-date group | 120 | 20 | 140 |

Filtering before truncation recovered 28 correct decisions relative to filtering afterward. The structured lookup matched that result with 40 fewer documents selected. At a one-document budget, that lookup also reached 120 correct decisions, but it held both members of every two-document conflict without reading either; it would miss a valid answer if a too-large tied group actually agreed. This is context volume, not token count or latency: lexical ranking still inspects indexed terms, and metadata lookup assumes a complete index.

**Failure that survived every budget:** all 20 mis-scoped-amendment fixtures still gave the old value under the structured lookup. A resolver cannot rescue a revision it cannot link to the right policy. Before using this design for real decisions, measure key and effective-date quality on independently annotated documents, and test how the application handles incomplete or conflicting metadata. No claim about production accuracy follows from this replay.

