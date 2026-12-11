"""Exact prefix-gated top-k over integer vectors. Python 3.10+, stdlib only.

In retrieval for an AI assistant, a short embedding prefix can cheaply form
a candidate list. The missing candidate may be the one the full vector
would rank first. This experiment cuts work only when it can prove that
unscored vectors cannot change the answer.

Run: python -B prefix_bound.py
Tests: python -B prefix_bound.py --test

Comparison: exhaustive full integer dot products vs. prefix top-24 then
full rerank vs. bounded prefix scan, all returning the top 5. The corpus
has 768 synthetic 64-D signed vectors per seed; 16 query vectors are drawn
after the corpus (192 held-out queries in each regime, seeds 1801–1812).
The first 16 coordinates form the prefix. The exact same random draws are
rescaled across regimes. There is no training or threshold fitting.

Regime        Fixed recall@5   Exact bounded top-5   Bounded score products
prefix-rich   960/960          192/192              2,697,744 / 9,437,184
balanced      268/960          192/192              9,437,136 / 9,437,184
tail-rich      39/960          192/192              9,437,184 / 9,437,184

The bounded search uses 71.4% fewer score products in the prefix-rich
fixture but saves nearly nothing in the other two. The cheaper fixed
shortlist costs 2,580,480 score products per regime and wins on work
in the prefix-rich fixture, where it also gets every answer right.
"Score products" count coordinate products in dot scores only. They do
not count bound arithmetic, sorting, indexing, memory or elapsed time.
Expect extra overhead when the bound is loose. This is not a model
benchmark or a wall-clock speedup; there are no learned embeddings here.

Why exact: Cauchy–Schwarz bounds the missing tail score by the product
of the Euclidean norms. With integer vector coordinates, the integer
square root of the squared norm product can safely round it down.
Process documents in descending upper-bound order, using smallest
document ID on ties. Stop when the next bound (including its tie key)
cannot beat the worst of the current k. Each later bound is no higher.
The guarantee applies to these integer dot products, not directly to
floating-point scores, an ANN candidate set, or ranking before quantization.

Research context: the adaptive shortlist in Matryoshka Representation
Learning (Kusupati et al., NeurIPS 2022) motivates the prefix baseline:
https://proceedings.neurips.cc/paper_files/paper/2022/hash/c32319f4868da7613d78af9993100e42-Abstract-Conference.html
Recent related work studies learned compact binary prefixes (Hua and
Xiao, arXiv v3, Dec 2026): https://arxiv.org/abs/2609.07276
This is an independent bound-vs-shortlist fixture, not a reproduction
of either paper or a claim that bound-based pruning itself is new.
"""
from dataclasses import dataclass
from heapq import heappush, heapreplace
from math import isqrt
import json
import random
import sys
import unittest


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def norm2(v):
    return dot(v, v)


@dataclass(frozen=True)
class Document:
    prefix: tuple
    tail: tuple
    tail_norm2: int


def build_index(vectors, split):
    vectors = tuple(map(tuple, vectors))
    if not vectors or not 0 < split < len(vectors[0]):
        raise ValueError("need nonempty vectors and a proper prefix")
    d = len(vectors[0])
    if any(len(v) != d or any(type(x) is not int for x in v) for v in vectors):
        raise ValueError("vectors must be same-width Python integers")
    return tuple(Document(v[:split], v[split:], norm2(v[split:])) for v in vectors)


def search(index, query, k, method, shortlist=24):
    split = len(index[0].prefix)
    if (not 1 <= k <= len(index) or len(query) != split + len(index[0].tail)
            or any(type(x) is not int for x in query)):
        raise ValueError("invalid k or query")
    if method not in {"exhaustive", "fixed", "bounded"}:
        raise ValueError("unknown method")
    qprefix, qtail = query[:split], query[split:]
    qnorm = norm2(qtail) if method == "bounded" else 0
    prefix = [dot(qprefix, d.prefix) for d in index]
    if method == "exhaustive":
        order = range(len(index))
    elif method == "fixed":
        if shortlist < k:
            raise ValueError("shortlist must contain at least k candidates")
        order = sorted(range(len(index)), key=lambda i: (-prefix[i], i))[:shortlist]
    else:
        # An integer tail dot cannot exceed floor(sqrt(||q_tail||² ||d_tail||²)).
        upper = [p + isqrt(qnorm * d.tail_norm2) for p, d in zip(prefix, index)]
        order = sorted(range(len(index)), key=lambda i: (-upper[i], i))
    heap = []
    tails = 0
    for i in order:
        # The same tie key is used for pruning, ranking and traversal.
        if method == "bounded" and len(heap) == k and (upper[i], -i) <= heap[0]:
            break
        key = (prefix[i] + dot(qtail, index[i].tail), -i)
        tails += 1
        if len(heap) < k:
            heappush(heap, key)
        elif key > heap[0]:
            heapreplace(heap, key)
    return tuple((-i, score) for score, i in sorted(heap, reverse=True)), tails


def fixtures(seed):
    rng = random.Random(seed)
    draw = lambda n: tuple(rng.randrange(-4, 5) for _ in range(n))
    docs = [draw(64) for _ in range(768)]
    queries = [draw(64) for _ in range(16)]
    for regime, (front, tail) in {"prefix-rich": (4, 1), "balanced": (1, 1),
                                   "tail-rich": (1, 4)}.items():
        rescale = lambda v: tuple(a * (front if i < 16 else tail) for i, a in enumerate(v))
        yield regime, tuple(map(rescale, docs)), tuple(map(rescale, queries))


def benchmark():
    keys = ("exhaustive", "fixed", "bounded")
    totals = {}
    for seed in range(1801, 1813):
        for regime, docs, queries in fixtures(seed):
            index = build_index(docs, 16)
            row = totals.setdefault(regime, {key: dict(queries=0, exact_order=0,
                                        hits=0, tail_evaluations=0, score_products=0)
                                        for key in keys})
            for query in queries:
                truth, _ = search(index, query, 5, "exhaustive")
                ids = {i for i, _ in truth}
                for key in keys:
                    result, n = search(index, query, 5, key)
                    m = row[key]
                    m["queries"] += 1
                    m["exact_order"] += result == truth
                    m["hits"] += len(ids & {i for i, _ in result})
                    m["tail_evaluations"] += n
                    m["score_products"] += 768 * 16 + n * 48
    return totals


class Checks(unittest.TestCase):
    def test_tail_only_winner(self):
        i = build_index([(2, 0), (1, 0), (0, 40)], 1)
        self.assertEqual(search(i, (1, 1), 1, "fixed", 2)[0], ((0, 2),))
        self.assertEqual(search(i, (1, 1), 1, "bounded")[0], ((2, 40),))

    def test_ties_use_document_id(self):
        i = build_index([(0, 0), (2, 1), (1, -2)], 1)
        self.assertEqual(search(i, (0, 0), 2, "bounded"), (((0, 0), (1, 0)), 2))

    def test_negative_scores(self):
        i = build_index([(-3, 0), (-2, -2), (-1, -3)], 1)
        self.assertEqual(search(i, (1, 1), 2, "bounded")[0], ((0, -3), (1, -4)))

    def test_zero_tails(self):
        i = build_index([(x, 0) for x in range(10)], 1)
        self.assertEqual(search(i, (1, 9), 2, "bounded"), (((9, 9), (8, 8)), 2))

    def test_no_floating_point_overflow(self):
        n = 10 ** 100
        i = build_index([(1, -n), (0, n)], 1)
        self.assertEqual(search(i, (1, n), 1, "bounded")[0], ((1, n*n),))

    def test_small_exhaustive_oracle(self):
        from itertools import product
        docs = tuple(product(range(-2, 3), repeat=3))
        for split in (1, 2):
            i = build_index(docs, split)
            for q in docs:
                for k in (1, 5, len(docs)):
                    expected = sorted(((j, sum(a*b for a,b in zip(v,q)))
                                       for j,v in enumerate(docs)),
                                      key=lambda p: (-p[1], p[0]))[:k]
                    self.assertEqual(search(i, q, k, "bounded")[0], tuple(expected))

    def test_bad_shape(self):
        with self.assertRaises(ValueError):
            build_index([(1, 2), (1,)], 1)
        with self.assertRaises(ValueError):
            search(build_index([(1, 2)], 1), (1, 2.5), 1, "bounded")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        unittest.main(argv=[sys.argv[0]], verbosity=2)
    elif not sys.argv[1:]:
        print(json.dumps(benchmark(), indent=2, sort_keys=True))
    else:
        raise SystemExit("usage: python prefix_bound.py [--test]")
