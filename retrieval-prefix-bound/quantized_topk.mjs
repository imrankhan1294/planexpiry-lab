import {pathToFileURL} from "node:url";

/**
 * Can a quantized top five still be exact?
 *
 * Run: node retrieval-prefix-bound/quantized_topk.mjs
 * Tests: node retrieval-prefix-bound/quantized_topk.mjs --test
 * Node.js 20+, no dependencies. All score arithmetic is exact BigInt.
 *
 * An assistant's retriever may score coarse embeddings cheaply and fetch
 * originals only for ambiguous candidates. A shortlist chosen by coarse
 * score can drop the real fifth result: with query [1] and documents
 * [4,5,5,80,79,4,78,76] (one dimension), the coarse top five ends in ID 0
 * while the exact top five ends in ID 1. The bounded scan returns ID 1.
 *
 * Store the squared residual ||d - Q(d)||², including clipping. By
 * Cauchy–Schwarz and integrality, q·d <= q·Q(d) +
 * floor(sqrt(||q||² ||d - Q(d)||²)). Sort these upper bounds, using original
 * document position to break ties. Once the next possible rank cannot
 * outrank the current exact kth, every remaining document is excluded.
 * Stable ties matter: a bound equal to kth score can still win on ID.
 *
 * Synthetic benchmark, seed 314159265, 128 queries per regime, 128
 * documents/query, 24 dimensions, k=5. No fitted parameters. Each query
 * has its own constructed corpus, conditioned on that query; this is a
 * stress test, not a held-out real embedding benchmark.
 *
 * Regime       Exact ordered    Quantized only   Original scores/query
 * Wide margin     128/128           34/128          5.00 / 128
 * Near cutoff     128/128           0/128            121.73 / 128
 * Clipping        128/128           0/128             12.77 / 128
 *
 * The oracle independently scores every original. Those checks aren't
 * counted in the certified pass. The pass still scores ALL coarse vectors,
 * sorts all bounds, stores metadata and needs originals. Rescore counts
 * aren't runtime, compressed storage, or ANN recall. The certificate
 * applies only within the fully enumerated candidate set; it cannot recover
 * documents omitted upstream. Near-cutoff data mostly defeats the saving.
 * Related reading (different method, not a baseline):
 * https://arxiv.org/abs/2405.12497 (randomized quantization for ANN)
 * https://arxiv.org/abs/2609.09854 (statistical decision preservation)
 * This fixture instead uses deterministic bounds for a fixed candidate set.
 */

const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0n);
const rank = (a, b) => a.score === b.score ? a.id - b.id : a.score > b.score ? -1 : 1;
const normSq = a => dot(a, a);

function isqrt(n) {
  if (n < 2n) return n;
  let x = 1n << BigInt(Math.ceil(n.toString(2).length / 2));
  for (;;) {
    const y = (x + n / x) / 2n;
    if (y >= x) return x;
    x = y;
  }
}

function coarse(v) {
  // Round (v + 2) / 4 downward; BigInt division truncates toward zero.
  const z = v + 2n;
  const step = (z < 0n ? z - 3n : z) / 4n;
  return 4n * (step < -7n ? -7n : step > 7n ? 7n : step);
}

function integerVector(values, dimension) {
  if (!Array.isArray(values) || values.length !== dimension || dimension === 0 ||
      values.some(v => typeof v !== "bigint" && !Number.isSafeInteger(v)) ||
      Object.keys(values).length !== dimension) {
    throw new TypeError("expected a dense vector of safe integers or BigInts");
  }
  return values.map(BigInt);
}

function build(documents) {
  if (!Array.isArray(documents) || !documents.length || !Array.isArray(documents[0])) {
    throw new TypeError("expected nonempty documents");
  }
  const dimension = documents[0].length;
  const original = Array.from(documents, row => integerVector(row, dimension));
  const metadata = original.map((row, id) => {
    const approximation = row.map(coarse);
    return {id, approximation, residual: normSq(row.map((v, i) => v - approximation[i]))};
  });
  return {dimension, metadata, original};
}

function scan(query, metadata, k, readOriginal) {
  if (!Number.isSafeInteger(k) || k < 1 || k > metadata.length) throw new RangeError("invalid k");
  const q2 = normSq(query);
  const bounds = metadata.map(({id, approximation, residual}) => ({
    id, score: dot(query, approximation) + isqrt(q2 * residual),
  })).sort(rank);
  const best = [];
  let rescored = 0;
  for (const bound of bounds) {
    if (best.length === k && rank(bound, best[k - 1]) >= 0) break;
    best.push({id: bound.id, score: dot(query, readOriginal(bound.id))});
    rescored++;
    best.sort(rank);
    if (best.length > k) best.pop();
  }
  return {ids: best.map(x => x.id), rescored};
}

function oracle(query, rows, k) {
  return rows.map((row, id) => {
    let score = 0n;
    for (let i = 0; i < query.length; i++) score += BigInt(row[i]) * query[i];
    return {id, score};
  }).sort((a, b) => a.score > b.score ? -1 : a.score < b.score ? 1 : a.id - b.id)
    .slice(0, k).map(row => row.id);
}

function trial(q, docs, k) {
  const {dimension, metadata, original} = build(docs);
  const query = integerVector(q, dimension);
  let reads = 0;
  const result = scan(query, metadata, k, id => { reads++; return original[id]; });
  check(reads === result.rescored, "observed original reads");
  return {...result, exact: oracle(query, docs, k),
    quantized: oracle(query, metadata.map(x => x.approximation), k)};
}

const equal = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
function check(condition, message) {
  if (!condition) throw new Error(message);
}

function benchmark() {
  let seed = 314159265;
  const draw = n => {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return Math.floor(seed * n / 4294967296);
  };
  const results = [];
  for (const regime of ["wide margin", "near cutoff", "clipping"]) {
    const record = {regime, queries: 128, documentsPerQuery: 128, exact: 0, quantizedOnly: 0, rescored: 0};
    for (let j = 0; j < record.queries; j++) {
      const q = Array.from({length: 24}, () => draw(7) - 3);
      const docs = Array.from({length: 128}, (_, i) => q.map(v => {
        if (regime === "wide margin") return (i < 5 ? 7 * v : 0) + draw(9) - 4;
        if (regime === "near cutoff") return 2 * v + draw(5) - 2;
        return (i % 8 === 0 ? 11 * v : 3 * v) + draw(17) - 8;
      }));
      if (j % 8 === 0) docs[4] = docs[3].slice();
      const t = trial(q, docs, 5);
      record.exact += Number(equal(t.ids, t.exact));
      record.quantizedOnly += Number(equal(t.quantized, t.exact));
      record.rescored += t.rescored;
    }
    check(record.exact === record.queries, regime + " diverged");
    results.push({...record, meanOriginalScores: record.rescored / record.queries});
  }
  return results;
}

function tests() {
  const clip = trial([1], [[4], [5], [5], [80], [79], [4], [78], [76]], 5);
  check(equal(clip.ids, [3,4,6,7,1]) && equal(clip.quantized, [3,4,6,7,0]), "clipping boundary");
  const tie = trial([1], [[4], [4], [4], [4], [4], [4]], 5);
  check(equal(tie.ids, [0,1,2,3,4]) && tie.rescored === 5, "stable ties");
  const zero = trial([0,0], [[1,-1], [3,0], [-100,80]], 2);
  check(equal(zero.ids, [0,1]) && zero.rescored === 2, "zero query");
  const huge = 10n ** 50n;
  const large = trial([huge,-huge], [[huge,-2n], [huge,-3n], [huge,1n]], 2);
  check(equal(large.ids, [1,0]), "beyond floating-point precision");
  for (let n = 0n; n < 1000n; n++) {
    const z = isqrt(n);
    check(z*z <= n && (z+1n)*(z+1n) > n, "integer root");
  }
  const vals = [-33, -3, -2, 0, 1, 28, 31];
  const docs = vals.flatMap(a => vals.map(b => [a,b]));
  for (const a of [-3,0,3]) for (const b of [-3,0,3]) for (const k of [1,5,49]) {
    const t = trial([a,b], docs, k);
    check(equal(t.ids, t.exact), "small exhaustive grid");
  }
  for (const [q, docs, k] of [[[1,2], [[0]], 1], [[0], [[0]], 0], [[1.2], [[0]], 1]]) {
    let rejected = false;
    try { trial(q, docs, k); }
    catch (e) { rejected = e instanceof TypeError || e instanceof RangeError; }
    check(rejected, "invalid request");
  }
  return "7 test groups passed";
}

export {build, scan};
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (process.argv.includes("--test")) console.log(tests());
  else console.log(JSON.stringify(benchmark(), null, 2));
}
