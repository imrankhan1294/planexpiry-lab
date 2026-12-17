/*
When an unlabeled incident queue lies: a synthetic label-shift stress test

A support team wants an early estimate of the share of tickets that will become
confirmed incidents. Labels arrive later; it has only a triage score histogram
today. Can it tell more confirmed incidents from a change in scoring behavior?

Run with Node.js 20+ (no dependencies):
  node research/incident-label-shift.cjs --test
  node research/incident-label-shift.cjs

Each scenario has 128 deterministic repetitions, each with two labeled source
histograms (4,000 samples per class) and an independently drawn unlabeled target
histogram (2,000 scores). Target truth is used only in the scorer. Scenarios share
seeds to pair comparisons. The score model is simulated, not fitted to real data.

Baselines: reuse the known 10% source prevalence; alternatively solve a single
moment using the high-score fraction. The guarded method projects the observed
three-bin histogram onto the segment connecting the two estimated reference
histograms. It withholds an estimate for weak separation or excess residual.
Its residual threshold is a conservative union bound over histogram errors
under independent draws within each histogram, not an interval for prevalence.
The weak-separation gate is a heuristic. No thresholds use target labels.

Held-out synthetic result (MAE in percentage points):
Scenario                 Reported     Fixed     Binary     Guarded on reported
Stable                    128/128       0.00      1.30       1.41
Higher incident rate      128/128      25.00      1.72       1.54
Visible scoring drift       0/128       0.00      1.30        N/A
Indistinguishable drift   128/128       0.00     24.95      24.99

For visible scoring drift the binary estimator happens to work because the top
bin is unchanged; the extra guard withholds all estimates anyway. In the final
case, both class-conditional histograms change so that 10% true prevalence has
exactly the same marginal score distribution as 35% under pure label shift.
No score-only rule can distinguish these two constructions. A passed gate is
not license to automate staffing or paging. Collect representative delayed
labels and monitor the class-conditional distributions before relying on it.

Background: Lipton et al. (ICML 2018), black-box shift estimation:
https://proceedings.mlr.press/v80/lipton18a.html
Garg et al. (ICML 2023), relaxed label-shift benchmark:
https://proceedings.mlr.press/v202/garg23a.html
More recent related work: LEAP estimates classifier accuracy under prior shift,
not verified ticket prevalence: https://doi.org/10.1007/s10994-025-06878-y
This toy experiment is not a reproduction of any paper's results.
*/
'use strict';
const dot = (a,b) => a.reduce((s,x,i)=>s+x*b[i],0);
const sub = (a,b) => a.map((x,i)=>x-b[i]);
const mix = (a,b,p) => a.map((x,i)=>x+p*(b[i]-x));
function rng(seed) {
  return () => {
    let x=seed|0;
    x^=x<<13; x^=x>>>17; x^=x<<5;
    seed=x>>>0;
    return seed/4294967296;
  };
}
function hist(p,n,random) {
  const c=[0,0,0];
  for(let i=0;i<n;i++) {const x=random(); c[x<p[0]?0:x<p[0]+p[1]?1:2]++;}
  return c.map(x=>x/n);
}
function fit(a,b,q,tol) {
  const d=sub(b,a), z=sub(q,a), denom=dot(d,d);
  const binary=d[2]===0?null:Math.min(1,Math.max(0,z[2]/d[2]));
  if(denom===0) return {binary,estimate:null,reason:'no-separation'};
  const p=Math.min(1,Math.max(0,dot(d,z)/denom));
  const residual=Math.sqrt(dot(sub(q,mix(a,b,p)),sub(q,mix(a,b,p))));
  // Conservative norm bound: three bins, one target and two source histograms.
  if(Math.sqrt(denom)<2*tol) return {binary,estimate:null,reason:'weak-separation'};
  return {binary,estimate:residual<=tol?p:null,reason:residual<=tol?'estimate':'off-mixture'};
}
const a=[.70,.23,.07], b=[.13,.32,.55], prior=.10;
const scenarios=[
  {name:'stable',truth:.10,qa:a,qb:b},
  {name:'higher incident rate',truth:.35,qa:a,qb:b},
  {name:'visible drift',truth:.10,qa:[.53,.40,.07],qb:[.04,.41,.55]},
  {name:'indistinguishable drift',truth:.10,qa:mix(a,b,.28),qb:mix(a,b,.98)}
];
function run() {
  const reps=128, sourceN=4000, targetN=2000;
  // Coordinate-wise two-sided Hoeffding + union bound, alpha=.05 across nine coordinates.
  const eps=n=>Math.sqrt(Math.log(18/.05)/(2*n));
  const tol=Math.sqrt(3)*(eps(sourceN)+eps(targetN));
  return scenarios.map(({name,truth,qa,qb})=>{
    let e0=0,e1=0,e2=0,e3=0,kept=0;
    for(let i=0;i<reps;i++){
      const j=1000003*(i+1);
      const aa=hist(a,sourceN,rng(j+17)),bb=hist(b,sourceN,rng(j+31));
      const q=hist(mix(qa,qb,truth),targetN,rng(j+59));
      const {estimate,binary}=fit(aa,bb,q,tol);
      e0+=Math.abs(prior-truth); e1+=Math.abs(binary-truth);
      if(estimate!==null) { kept++; e2+=Math.abs(estimate-truth); e3+=Math.abs(binary-truth); }
    }
    const pp=(x,n)=>n?+(100*x/n).toFixed(2):null;
    return {name,kept,reps,priorMAE:pp(e0,reps),binaryMAE:pp(e1,reps),
      binaryOnKeptMAE:pp(e3,kept),guardedOnKeptMAE:pp(e2,kept)};
  });
}
function test() {
  const assert=(condition)=>{if(!condition) throw Error('test failed');};
  const near=(x,y)=>Math.abs(x-y)<1e-12;
  assert(near(fit(a,b,mix(a,b,.35),.06).estimate,.35));
  assert(fit(a,b,mix(scenarios[2].qa,scenarios[2].qb,.10),.06).reason==='off-mixture');
  assert(fit(a,a,a,.06).reason==='no-separation');
  const almost=mix(a,b,.01);
  assert(fit(a,almost,a,.06).reason==='weak-separation');
  assert(near(fit(a,b,a,.06).estimate,0)&&near(fit(a,b,b,.06).estimate,1));
  assert(mix(scenarios[3].qa,scenarios[3].qb,.10).every((x,i)=>near(x,mix(a,b,.35)[i])));
  assert(hist(a,123,rng(17)).every((x,i)=>x===hist(a,123,rng(17))[i]));
  assert(JSON.stringify(run())===JSON.stringify(run()));
  return '8 checks passed';
}
if (require.main===module) {
  if(process.argv.includes('--test')) console.log(test());
  else console.log(JSON.stringify(run(),null,2));
}
module.exports={run,test,fit};
