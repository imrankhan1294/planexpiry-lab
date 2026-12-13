/**
 * Run: node --test retrieval-prefix-bound/snapshot_topk.test.mjs
 * These fixtures model complete, immutable in-memory generations only.
 */
import {test} from "node:test";
import assert from "node:assert/strict";
import {build, scan} from "./quantized_topk.mjs";

const old = [[20], [1]];
const query = [1n];
const traceScan = (index, rows) => {
  const reads = [];
  try {
    const result = scan(query, index.metadata, 1, id => {
      reads.push(id);
      if (!rows[id]) throw new Error("missing original");
      return rows[id];
    });
    return {ids: result.ids, reads};
  } catch (e) {
    if (e.message !== "missing original") throw e;
    return {ids: null, reads};
  }
};
const exhaustive = rows => rows.flatMap((row, id) => row ? [{id, score: Number(row[0])}] : [])
  .sort((a, b) => b.score - a.score || a.id - b.id)[0].id;

function generation(rows) {
  const index = build(rows);
  index.original.forEach(Object.freeze);
  index.metadata.forEach(row => {Object.freeze(row.approximation); Object.freeze(row);});
  Object.freeze(index.original);
  Object.freeze(index.metadata);
  return Object.freeze(index);
}
function serve(store, requested, latest, requireLatest) {
  const name = requireLatest ? latest : requested;
  const index = store.get(name);
  if (!index) return {status: "hold", generation: name};
  const result = traceScan(index, index.original);
  assert.ok(result.ids !== null);
  return {status: "exact-as-of", generation: name, ...result};
}
const cases = [
  {name: "unchanged", live: [[20], [1]], mixed: [0], liveWinner: 0},
  {name: "hidden loser becomes winner", live: [[20], [100]], mixed: [0], liveWinner: 1},
  {name: "fetched winner replaced", live: [[0], [1]], mixed: [1], liveWinner: 1},
  {name: "new candidate inserted", live: [[20], [1], [100]], mixed: [0], liveWinner: 2},
  {name: "previous winner deleted", live: [null, [1]], mixed: null, liveWinner: 1},
  {name: "stable tie", past: [[20], [20]], live: [[20], [20]], mixed: [0], liveWinner: 0}
];

for (const c of cases) test(c.name, () => {
  const past = c.past ?? old;
  const store = new Map([["g0", generation(past)]]);
  const unsafe = traceScan(store.get("g0"), c.live.map(row => row?.map(BigInt)));
  assert.deepEqual(unsafe.ids, c.mixed);
  assert.equal(exhaustive(c.live), c.liveWinner);
  assert.deepEqual(serve(store, "g0", "g1", false).ids, [exhaustive(past)]);
  if (c.name === "hidden loser becomes winner" || c.name === "new candidate inserted") {
    assert.deepEqual(unsafe.reads, [0]);
    assert.notEqual(unsafe.ids[0], c.liveWinner);
  }
});
test("hold if the requested generation is unavailable", () => {
  const store = new Map();
  assert.deepEqual(serve(store, "g0", "g1", false), {status: "hold", generation: "g0"});
});
test("when latest is required, never fall back to the old snapshot", () => {
  const fresh = [[20], [100]];
  const store = new Map([["g0", generation(old)]]);
  assert.deepEqual(serve(store, "g0", "g1", true), {status: "hold", generation: "g1"});
  store.set("g1", generation(fresh));
  assert.deepEqual(serve(store, "g0", "g1", true), {
    status: "exact-as-of", generation: "g1", ids: [exhaustive(fresh)], reads: [1]
  });
});
