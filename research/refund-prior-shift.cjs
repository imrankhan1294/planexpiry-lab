#!/usr/bin/env node
'use strict';
/*
Refund triage under a hidden change in what the score means
Run: node research/refund-prior-shift.cjs [--self-test]
Node 18+, no dependencies, input files, network, or real refund actions.

A hypothetical scoring service bins refund claims from low to high suspicion.
Offer a human review, release, or hold. A missed improper refund costs 800
units, a wrongful hold 100, and review 25. Review is assumed perfect.
Costs are synthetic and are NOT proposed operating policy.

Reference: Lipton, Wang & Smola (ICML 2018), https://proceedings.mlr.press/v80/lipton18a.html
This is a discrete mixture illustration inspired by label-shift correction,
not a replication of their estimator. For recent work on diagnosing
conditional coverage (a different task), see Braun et al. (ICML 2026):
https://proceedings.mlr.press/v306/braun26c.html . A change in the score's
meaning can evade an unlabeled histogram monitor; review a labeled audit sample
before increasing auto-holds. In practice, audit labels must cover all actions. The source score distributions are known
exactly. No finite-sample accuracy or performance on merchant data is claimed.

Source and independent target cohorts are synthetic frequency tables. Target
prevalence changes by resampling classes in fixed proportions, not by learning
from target outcomes. A stress cohort exchanges 116 labeled examples between
bins without changing even one unlabeled bin count or total class count.
Expected results (cost units; reviews in parentheses):
                     source         adjusted       oracle
  stable             14600 (360)    14600 (360)    14600 (360)
  label prior only   37550 (702)    30000 (1072)   30000 (1072)
  aliased shift     140350 (702)    41600 (1072)   34200 (1208)
The adjustment cuts cost by ~20% under pure prior shift, while requiring 370
more reviews. Under aliased shift it makes 148 false holds, versus 32 when the
model assumptions hold. Both cohorts look identical without labels; the method
still lowers modelled cost versus freeze in this setting, but the holds are not
validated by the apparent prevalence match. No queue limit or review errors.

The oracle sees target labels and is a lower bound, not a deployment policy.
*/
const assert = require('node:assert/strict');
const source = [[594,6],[162,18],[60,40],[24,56],[8,32]];
const costs = {miss:800, falseHold:100, review:25};
const priorShift = source.map(([good,bad])=>[good,4*bad]);
const aliasShift = priorShift.map(row=>row.slice());
for (const [i,n] of [[3,16],[4,100]]) {
  aliasShift[0][0]-=n; aliasShift[0][1]+=n;
  aliasShift[i][0]+=n; aliasShift[i][1]-=n;
}
const mass = rows=>rows.reduce((acc,[g,b])=>[acc[0]+g,acc[1]+b],[0,0]);
const bands = rows=>rows.map(([g,b])=>g+b);
const posterior = rows=>rows.map(([g,b])=>b/(g+b));
const centers = source.map((_,i)=>i/4);
const mean = counts=>counts.reduce((n,c,i)=>n+c*centers[i],0)/counts.reduce((n,c)=>n+c,0);
const clamp = x=>Math.max(0,Math.min(1,x));

// Solve the class-conditional mean-score mixture via unlabeled target counts.
function estimate(counts) {
  const good=mean(source.map(r=>r[0])), bad=mean(source.map(r=>r[1]));
  assert.ok(bad>good, 'unidentified source mixture');
  return clamp((mean(counts)-good)/(bad-good));
}
function adjust(counts) {
  const p=estimate(counts), [g,b]=mass(source);
  return source.map(([good,bad])=>{
    const x=(good/g)*(1-p), y=(bad/b)*p;
    return y/(x+y);
  });
}
// Stable tie-breaking: review before release before hold.
function action(p) {
  const options=[['review',costs.review],['release',costs.miss*p],['hold',costs.falseHold*(1-p)]];
  return options.reduce((best,next)=>next[1]<best[1]-1e-9?next:best)[0];
}
function evaluate(target, policy) {
  let n=0, reviews=0, extraLoss=0, misses=0, falseHolds=0;
  target.forEach(([g,b],i)=>{
    n+=g+b;
    if(policy[i]==='review') reviews+=g+b;
    else if(policy[i]==='release') misses+=b;
    else if(policy[i]==='hold') falseHolds+=g;
    else throw Error('invalid action');
  });
  extraLoss=reviews*costs.review+misses*costs.miss+falseHolds*costs.falseHold;
  return {n,reviews,misses,falseHolds,extraLoss};
}
function evaluateAll() {
  return Object.entries({stable:source,priorShift,aliasShift}).flatMap(([scenario,rows])=>{
    const counts=bands(rows), [g,b]=mass(rows);
    const policies={source:posterior(source),adjusted:adjust(counts),oracle:posterior(rows)};
    return Object.entries(policies).map(([method,p])=>({
      scenario,method,estimatedPrior:estimate(counts),actualPrior:b/(g+b),
      actions:p.map(action).join('/'),...evaluate(rows,p.map(action))
    }));
  });
}
function selfTest() {
  assert.deepEqual(bands(priorShift),bands(aliasShift));
  assert.deepEqual(mass(priorShift),mass(aliasShift));
  assert.notDeepEqual(posterior(priorShift),posterior(aliasShift));
  assert.ok(adjust(bands(priorShift)).every((p,i)=>Math.abs(p-posterior(priorShift)[i])<1e-12));
  for(const target of [source,priorShift,aliasShift]) {
    let best=Infinity;
    for(let mask=0;mask<243;mask++){
      let k=mask; const seq=target.map(()=>{const a=['release','hold','review'][k%3]; k=Math.floor(k/3); return a;});
      best=Math.min(best,evaluate(target,seq).extraLoss);
    }
    assert.equal(best,evaluate(target,posterior(target).map(action)).extraLoss);
  }
  return 'tests passed (729 candidate policies)';
}
module.exports={evaluateAll,selfTest};
if(require.main===module){
  if(process.argv.includes('--self-test')) console.log(selfTest());
  else console.log(JSON.stringify(evaluateAll(),null,2));
}
