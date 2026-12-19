'use strict';
/*
Revision-aware coverage replay (Node 24, no packages)
  node research/forecast-revision-replay.cjs --self-test
  node research/forecast-revision-replay.cjs

An ETA interval dashboard has to report whether a fixed batch reached 90%
coverage even when delivery labels are retried, corrected, or disputed.
Each simulated batch contains 100 labels; 128 deterministic seeds each
at 88% and 92% final coverage. Every policy sees the same events. The
generating outcomes are the reference verdict, not arrival order.

At tick 7, correct / wrong / pending across 256 synthetic batches:
  first arrival    176 /  80 /   0
  last arrival     144 / 112 /   0
  highest revision 125 /   0 / 131
  sealed only        0 /   0 / 256
Highest revision still gives 23 wrong verdicts at tick 3. At tick 8,
sealed only returns 12 correct verdicts and holds 244. Both resolve
all 256 correctly at tick 10, when final revisions have arrived.

The deterministic coverage bounds are [known hits / N, 1 - known misses / N],
not statistical intervals. The sealed policy uses source-declared immutable
final labels, never infers finality from a revision number, and invalidates
the report on a detected seal violation. A false first seal can still make
a wrong decision until contradicted. With no seals, it may never decide.
Tick values are simulation times, not measured processing latency. These
counts characterize these generated streams, not production reliability or
a new conformal predictor. No customer or external data is used.

Related: https://arxiv.org/abs/2609.07251 addresses delayed feedback for
adaptive prediction intervals. This replay instead evaluates an already
issued batch using mutable label arrivals; it does not implement that paper.
*/
const assert=require('node:assert/strict');
function bounds(n,h,m) {
  const k=Math.ceil(9*n/10);
  return h>=k?'meets':n-m<k?'below':'pending';
}
function verdict(ids,events,cutoff,mode) {
  const state=new Map();
  for (const e of events.filter(e=>e.tick<=cutoff && ids.has(e.id)).sort((a,b)=>a.tick-b.tick||a.order-b.order)) {
    const old=state.get(e.id);
    if(mode==='first' && old) continue;
    if(mode==='sealed') {
      if(!e.seal && !old) continue;
      if(old && !e.seal && e.rev<old.rev) continue; // late provisional retry
      if(old && (e.rev!==old.rev || e.hit!==old.hit || !e.seal)) {
        state.set(e.id,{rev:Math.max(e.rev,old.rev),bad:true}); continue;
      }
      if(old?.bad || !e.seal) continue;
    }
    if(mode==='highest' && old) {
      if(e.rev<old.rev) continue;
      if(e.rev===old.rev) {
        if(e.hit!==old.hit) state.set(e.id,{...old,bad:true});
        continue;
      }
    }
    state.set(e.id,e);
  }
  let h=0,m=0,bad=0;
  for(const e of state.values()) { if(e.bad) bad++; else if(e.hit) h++; else m++; }
  // A violation of seal semantics invalidates the report; do not silently recompute.
  return mode==='sealed' && bad?'invalid':bounds(ids.size,h,m);
}
function cohort(seed,hits) {
  let r=(seed*7919+hits)>>>0, order=0;
  const u=()=> (r=(Math.imul(r,1664525)+1013904223)>>>0)/4294967296;
  const ids=new Set(), events=[];
  for(let id=0;id<100;id++) {
    ids.add(id);
    const hit=id<hits, v1=u()<(hit ? 0.06 : 0.45) ? !hit : hit;
    const add=(tick,rev,h,seal=false)=>events.push({id,rev,hit:h,tick,seal,order:order++});
    const corr=u()<.18?6:2;
    add(1,1,v1);add(corr,2,hit);
    if(u()<.22) add(corr+1,2,hit);
    if(u()<.40) add(3,1,v1);
    if(u()<.06) add(7,2,!hit);
    add(u()<.65?8:10,3,hit,true);
  }
  return {ids,events};
}
function replay() {
  const modes=['first','last','highest','sealed'], ticks=[3,7,8,10], out=[];
  for(const tick of ticks) for(const mode of modes) {
    const row={tick,mode,right:0,wrong:0,pending:0,invalid:0};
    for(const h of [88,92]) for(let seed=1;seed<=128;seed++) {
      const {ids,events}=cohort(seed,h), observed=verdict(ids,events,tick,mode);
      if(observed==='pending'||observed==='invalid') row[observed]++;
      else row[observed===bounds(100,h,100-h)?'right':'wrong']++;
    }
    out.push(row);
  }
  return out;
}
function selfTest() {
  let count=0;
  for(let n=1;n<=100;n++) for(let h=0;h<=n;h++) for(let m=0;m<=n-h;m++) {
    let above=false,below=false;
    for(let x=0;x<=n-h-m;x++) { if((h+x)*10>=9*n) above=true; else below=true; }
    assert.equal(bounds(n,h,m),above&&below?'pending':above?'meets':'below');
    count++;
  }
  assert.equal(count,176850);
  const {ids,events}=cohort(3,92);
  for(const mode of ['first','last','highest','sealed']) {
    assert.equal(verdict(ids,events,7,mode),verdict(ids,events.slice().reverse(),7,mode));
  }
  const one=new Set([1]), e={id:1,tick:1,order:0,rev:3,hit:true,seal:true};
  assert.equal(verdict(one,[e,{...e,id:99,hit:false}],2,'sealed'),'meets');
  assert.equal(verdict(one,[e,{...e,tick:2}],2,'sealed'),'meets');
  assert.equal(verdict(one,[e,{...e,tick:2,rev:4,hit:false}],2,'sealed'),'invalid');
  assert.equal(verdict(one,[e,{...e,tick:2,hit:false}],2,'highest'),'pending');
  assert.equal(verdict(one,[e,{...e,tick:2,hit:false,rev:1,seal:false}],2,'sealed'),'meets');
  for(const r of replay().filter(r=>r.mode==='sealed')) assert.equal(r.wrong,0);
  return count;
}
if (require.main===module) {
  if(process.argv.includes('--self-test')) console.log(selfTest()+' bound cases checked');
  else console.log(JSON.stringify(replay(),null,2));
}
