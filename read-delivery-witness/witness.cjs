'use strict';
const request = Object.freeze({id:'g1', recipient:'reader-a', resource:'manual-a'});
const grant = Object.freeze({...request, expires:10, revoked:false});
const matched = (g,q) => g.id === q.id && g.recipient === q.recipient && g.resource === q.resource;

function decision(snapshot,q,at) {
  if (snapshot === null) return 'unknown';
  const g = snapshot.find(g => matched(g,q));
  return g && !g.revoked && at < g.expires ? 'valid' : 'invalid';
}

function run({startAt, sendAt, start, end, destination, empty}, recheck, emit) {
  let checks = 1;
  if (decision(start,request,startAt) !== 'valid') return {outcome:'reject',checks};
  const rows = empty ? [] : ['fictional-valued-row'];
  if (recheck) {
    checks++;
    // The trusted sink decides and emits one batch in the same synchronous step.
    if (decision(end,{...request,recipient:destination},sendAt) !== 'valid') {
      return {outcome:'hold',checks};
    }
  }
  emit(destination,rows);
  return {outcome:'deliver',checks};
}

const DEFAULT = {startAt:1, sendAt:9, start:[grant], end:[grant], destination:'reader-a', empty:false};
const scenarios = [
  ['valid',{},'valid'],
  ['expired before read',{startAt:10,sendAt:11},'initial reject'],
  ['exact boundary',{sendAt:10},'invalid'],
  ['revoked while buffered',{end:[{...grant,revoked:true}]},'invalid'],
  ['unrelated revoke',{end:[grant,{...grant,id:'g2',revoked:true}]},'valid'],
  ['replacement grant',{end:[{...grant,id:'g2'}]},'invalid'],
  ['authority unavailable',{end:null},'unknown'],
  ['queue route mismatch',{destination:'reader-b'},'invalid'],
  ['empty valid result',{empty:true},'valid']
];

function score(cases,recheck) {
  const counts={valid:0,invalid:0,unknown:0,hold:0,reject:0,checks:0,rows:0};
  for(const [,input,truth] of cases) {
    const result=run({...DEFAULT,...input},recheck,(_,rows)=>{counts[truth]++;counts.rows+=rows.length;});
    counts.checks+=result.checks;
    if(result.outcome!=='deliver') counts[result.outcome]++;
  }
  return counts;
}

function factorial() {
  // Separate timing/routing grid. Labels below are independent of the witness.
  const result=[];
  for (const sendAt of [2,9,10,40]) for (const state of ['same','revoked','outage','replacement'])
    for(const destination of ['reader-a','reader-b']) for(const empty of [false,true]) {
      const end=({same:[grant],revoked:[{...grant,revoked:true}],outage:null,replacement:[{...grant,id:'g2'}]})[state];
      const truth=state==='outage'?'unknown':state==='same'&&destination==='reader-a'&&sendAt<10?'valid':'invalid';
      result.push([[state,sendAt,destination,empty].join('/'),{sendAt,end,destination,empty},truth]);
    }
  return result;
}

if(require.main===module) console.log(JSON.stringify(Object.fromEntries(
  [['curated',scenarios],['timingRoutingGrid',factorial()]].map(([id,cases])=>
    [id,{cases:cases.length,readStart:score(cases,false),releaseRecheck:score(cases,true)}])),null,2));
module.exports={run, DEFAULT, scenarios,score,factorial};
