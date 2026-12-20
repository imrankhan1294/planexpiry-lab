'use strict';
// Budgeted feature acquisition for synthetic parcel exception triage.
// Run: node research/parcel-feature-budget.cjs [--trace]
// Node 22+, no dependencies. Separate training and held-out seed ranges.
// Prior art: Kobayashi et al., ICML 2026,
// https://proceedings.mlr.press/v306/kobayashi26a.html
// This is a small original diagnostic, not an implementation of that paper.
// One lookup per routed parcel; all policies receive exactly 300 per batch.
// Simulated accuracies only. No real shipments, money, or vendor data.
// Held-out errors / 57,600 parcels per condition (same labels and cheap inputs):
//                    cheap-only  uniform  uncertainty  learned value
//   stable               16,864   14,749       13,853         10,673
//   lookup shift         16,864   17,967       18,508         20,305
// Errors are equally weighted; no operating cost or latency is estimated.
// Random, uncertainty, and value use the same frozen prediction tables.
// Value ranks the empirical drop in 0/1 error, conditional on visible
// inputs; uncertainty ranks cheap-only error. Ties use a seeded draw.
// The budget is applied to a whole known batch, not an online arrival stream.
// Full-feature labeled training is assumed; selection bias is not simulated.
// Failure mode: the profile's lookup silently becomes unreliable; the
// frozen policy is not shift-robust. Unacquired features are never scored.
const assert = require('node:assert/strict');

function batch(seed, shifted) {
  let state = seed;
  const uniform = () => ((state = (Math.imul(1664525, state) + 1013904223) >>> 0) / 4294967296);
  return Array.from({length: 900}, (_, id) => {
    const g = id % 3; // 0: clean scan; 1: ambiguous / strong lookup; 2: ambiguous / weak lookup
    const y = +(uniform() < .5);
    const cheap = uniform() < [.92, .60, .60][g] ? y : 1-y;
    const lookup = uniform() < [ .66, shifted ? .42 : .92, .58 ][g] ? y : 1-y;
    return {id, g, y, cheap, lookup, tie: uniform()};
  });
}

const fit = () => {
  const simple = Array.from({length:6},()=>[0,0]);
  const expanded = Array.from({length:12},()=>[0,0]);
  for (let seed = 1; seed <= 96; seed++) for (const r of batch(seed, false)) {
    simple[2*r.g+r.cheap][r.y]++;
    expanded[4*r.g+2*r.cheap+r.lookup][r.y]++;
  }
  const best = counts => +(counts[1] > counts[0]);
  const errors = counts => Math.min(...counts);
  const score = simple.map((counts,i)=>{
    const n = counts[0]+counts[1];
    assert(n>0);
    const before=errors(counts); 
    const after=errors(expanded[2*i])+errors(expanded[2*i+1]);
    return {uncertainty:before/n, value:(before-after)/n, cheap:best(counts),
      after:[best(expanded[2*i]),best(expanded[2*i+1])]};
  });
  return score;
};

const trained = fit();
const modes = ['uniform','uncertainty','value'];
const trace = [];
const output = [];
for (const shifted of [false,true]) for (const mode of ['cheap-only',...modes]) {
  const result = {shifted,mode,cases:0,lookups:0,errors:0,lookupsByGroup:[0,0,0],errorsByGroup:[0,0,0]};
  for (let seed=1001; seed<=1064; seed++) {
    const rows = batch(seed, shifted);
    const quota=mode==='cheap-only'?0:300;
    const key=r=>modes.slice(1).includes(mode)?trained[2*r.g+r.cheap][mode]:0;
    const selected = new Set([...rows].sort((a,b)=>key(b)-key(a)||a.tie-b.tie||a.id-b.id)
      .slice(0,quota).map(r=>r.id));
    assert.equal(selected.size,quota);
    const picks = [];
    for(const r of rows) {
      const scored=trained[2*r.g+r.cheap];
      const acquired=selected.has(r.id);
      const prediction=acquired?scored.after[r.lookup]:scored.cheap;
      result.cases++;
      result.lookups+=+acquired;
      result.lookupsByGroup[r.g]+=+acquired;
      result.errors+=+(r.y!==prediction);
      result.errorsByGroup[r.g]+=+(r.y!==prediction);
      picks.push(+acquired);
    }
    if(process.argv.includes('--trace')) trace.push({seed,shifted,mode,picks});
  }
  assert.equal(result.lookups,64*(mode==='cheap-only'?0:300));
  assert.equal(result.errors,result.errorsByGroup.reduce((a,b)=>a+b,0));
  assert.equal(result.cases,57600);
  output.push(result);
}
console.log(JSON.stringify(process.argv.includes('--trace')?{output,trace}:output,null,2));
