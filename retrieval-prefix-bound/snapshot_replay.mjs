/** Seeded synthetic replay of stale bounds against version-matched scans. */
import assert from "node:assert/strict";
import {build, scan} from "./quantized_topk.mjs";

let seed = 192874;
const int = n => {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return (seed >>> 8) % n;
};
const top = (q, rows, k) => {
  const scored = [];
  for (const [id, row] of rows.entries()) {
    let score = 0;
    for (let d = 0; d < q.length; d++) score += q[d] * row[d];
    scored.push({id, score});
  }
  return scored.sort((a, b) => b.score - a.score || a.id - b.id).slice(0, k).map(x => x.id);
};
const equal = (a, b) => a.length === b.length && a.every((id, i) => id === b[i]);

for (const kind of ["small perturbation", "previously weak row promoted"]) {
  let mixedExact = 0, freshExact = 0, pinnedExact = 0, mixedReads = 0, freshReads = 0;
  for (let i = 0; i < 128; i++) {
    const k = 5;
    const q = Array.from({length: 12}, () => 1 + int(4));
    const old = Array.from({length: 64}, () => q.map(() => int(25) - 12));
    const changed = old.map(row => row.slice());
    const id = kind === "small perturbation" ? int(old.length) : top(q, old, old.length).at(-1);
    if (kind === "small perturbation") changed[id][int(q.length)] += int(5) - 2;
    else changed[id] = q.map(x => x * 40);
    const before = build(old), after = build(changed);
    const observed = (index, current) => {
      let reads = 0;
      const {ids} = scan(q.map(BigInt), index.metadata, k, row => { reads++; return current[row]; });
      return {ids, reads};
    };
    const mixed = observed(before, after.original), fresh = observed(after, after.original);
    const pinned = observed(before, before.original);
    const expected = top(q, changed, k);
    mixedExact += Number(equal(mixed.ids, expected));
    freshExact += Number(equal(fresh.ids, expected));
    pinnedExact += Number(equal(pinned.ids, top(q, old, k)));
    mixedReads += mixed.reads;
    freshReads += fresh.reads;
  }
  assert.equal(freshExact, 128);
  assert.equal(pinnedExact, 128);
  console.log(JSON.stringify({kind, cases: 128, mixedExact, freshExact, pinnedExact, mixedReads, freshReads}));
}
