#!/usr/bin/env node
'use strict';
// Synthetic delivery ETA intervals: can "90% coverage" hide a depot?
// Node 18+, no packages or network. Run normally for JSON or --self-test.
// A delivery ETA dashboard can look calibrated overall while a smaller depot
// is badly undercovered. Compare raw residuals pooled across depots, pooled
// residuals divided by a supplied depot scale, and separate depot quantiles.
//
// 128 independent seeded calibration/test replications. In each, calibrate on
// 480 common + 24 rare depot residuals; freeze the three policies before testing.
// Each scenario has 400 held-out rows per replication. The first rare share is
// 5%, the next two 35%; only the last multiplies rare residuals by 1.8. Scenarios
// share random draws within each depot where counts overlap. These are synthetic
// data and fixed mixture counts, not a claim of exchangeability for pooled data.
// Metric: fraction inside the interval and mean full interval width in minutes.
//
// Scenario/policy                 Overall       Rare     Width
// stable/pooled                   89.87%     30.78%     7.46
// stable/scaled                   89.93%     90.86%     7.92
// stable/group                    89.93%     91.64%     7.98
// mix/pooled                      71.40%     31.46%     7.46
// mix/scaled                      89.89%     90.00%    12.24
// mix/group                       90.28%     91.19%    12.73
// mix-plus-residual-shift/pooled  66.40%     17.17%     7.46
// mix-plus-residual-shift/scaled  76.11%     50.65%    12.24
// mix-plus-residual-shift/group   77.20%     53.81%    12.73
//
// The known-scale baseline only has its advantage if a reliable scale exists
// before evaluation; the generator supplies it here. Separate calibration does
// not require that input but has just 24 rare calibration rows per replicate and
// is more variable. These are simulation averages, not uncertainty bounds, and
// the stress case illustrates that relabeling groups cannot fix changed error
// behavior within them. Monitor cohort coverage and hold or recalibrate if
// warranted; this demo does not implement a production hold rule.
//
// Related work: Gibbs, Cherian & Candès (2025), https://doi.org/10.1093/jrsssb/qkaf008
// This is ordinary split calibration by predefined strata, not their method.

function rng(seed) {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return (state + 0.5) / 4294967296;
  };
}

function q90(xs) {
  const k = Math.ceil((xs.length + 1) * 0.9);
  return k > xs.length ? Infinity : [...xs].sort((a, b) => a - b)[k - 1];
}

const scales = [4, 12];
function residual(random, group, shift = false) {
  // Light center, heavier tail. Known simulator scales are available to
  // the scaled baseline at inference; they are not fitted on test labels.
  const u = random();
  const shape = u < 0.95 ? u : 0.95 + 9 * (u - 0.95);
  return scales[group] * shape * (shift && group === 1 ? 1.8 : 1);
}

function policy(cal) {
  const pooled = q90(cal.flat());
  const byGroup = cal.map(q90);
  const normalized = q90(cal.flatMap((xs, g) => xs.map(x => x / scales[g])));
  return {
    pooled: [pooled, pooled],
    scaled: scales.map(s => s * normalized),
    group: byGroup,
  };
}

function benchmark() {
  const totals = {};
  for (let rep = 0; rep < 128; rep++) {
    const random = rng(710003 + rep * 9217);
    const cal = [480, 24].map((n, g) => Array.from({length:n}, () => residual(random, g)));
    const rules = policy(cal);
    for (const [name, counts, shift] of [
      ['stable', [380, 20], false],
      ['mix', [260, 140], false],
      ['mix-plus-residual-shift', [260, 140], true],
    ]) {
      const test = rng(9122617 + rep * 751); // same stream between scenarios
      for (let g = 0; g < 2; g++) {
        const scores = Array.from({length:counts[g]}, () => residual(test, g, shift));
        for (const [rule, radii] of Object.entries(rules)) {
          const id = name + '/' + rule;
          const row = (totals[id] ??= [{n:0, covered:0, width:0}, {n:0, covered:0, width:0}])[g];
          row.n += scores.length;
          row.covered += scores.filter(x => x <= radii[g]).length;
          row.width += scores.length * 2 * radii[g];
        }
        // Move each group's start to its own stream regardless of mixture.
        // Group 1 restarts below via a fixed-length preamble.
        if (g === 0) for (let skipped = counts[0]; skipped < 380; skipped++) test();
      }
    }
  }
  return Object.fromEntries(Object.entries(totals).map(([id, [a,b]]) => [id, {
    coverage: (a.covered + b.covered) / (a.n + b.n),
    rareCoverage: b.covered / b.n,
    meanWidthMinutes: (a.width + b.width) / (a.n + b.n),
    cases: a.n + b.n,
    rareCases: b.n,
    rareCovered: b.covered,
  }]));
}

function selfTest() {
  const assert = (ok, why) => { if (!ok) throw new Error(why); };
  assert(q90([1,2,3,4,5,6,7,8]) === Infinity, 'unattainable quantile');
  assert(q90([9,1,2,3,4,5,6,7,8]) === 9, 'finite sample rank');
  assert(q90(Array(24).fill(0).map((_, i) => i + 1)) === 23, 'rare stratum rank');
  const p = policy([Array(480).fill(2), Array(24).fill(6)]);
  assert(p.pooled.join() === '2,2' && p.scaled.join() === '2,6' &&
         p.group.join() === '2,6', 'known constant fixture');
  const b = benchmark();
  assert(Object.values(b).every(x => x.cases === 51200), 'all evaluations counted');
  for (const m of ['pooled','scaled','group']) {
    assert(b['mix/'+m].rareCases === 17920, 'holdout mix size');
    assert(b['mix/'+m].rareCovered >= b['mix-plus-residual-shift/'+m].rareCovered,
           'increased residuals cannot add coverage with fixed thresholds');
  }
  assert(JSON.stringify(b) === JSON.stringify(benchmark()), 'deterministic replay');
}

if (process.argv.includes('--self-test')) {
  selfTest();
  console.log('Self-tests passed.');
} else {
  console.log(JSON.stringify(benchmark(), null, 2));
}
