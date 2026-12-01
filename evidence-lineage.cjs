/*
Evidence Lineage | PlanExpiry Lab
Run: node evidence-lineage.cjs
Test: node evidence-lineage.cjs --self-test
No network, dependencies, external accounts or actions.

A fictional supply agent reads a Boolean stock signal. Two endpoints replay
one upstream catalog, while a warehouse and carrier publish separate signals.
An authority endpoint represents a current read from the system of record in
this deliberately simplified model. Read all available endpoint observations
once; this measures decision quality, not request or latency savings.

Endpoints: two matching endpoint names; Lineage: two matching declared
upstreams. Both abstain on no quorum or a split quorum. Direct: use only
the authoritative read, or hold. Every policy sees the same input and no
policy gets the labeled truth. The clean regime is a sanity case; the other
regimes are separate stress sets. No parameters are trained or optimized.
Each regime crosses both true states with all 32 availability patterns,
equally weighted. There are 64 cases per regime, not production rates.

Wrong resolutions: clean 0/0/0; shared stale catalog 12/0/0;
mislabeled mirror 12/12/0; second stale source 32/24/0.
Clean correct resolutions: 44/40/32. Direct is correct in exactly 32
scenarios per regime by construction; it cannot resolve without authority.
Even correctly labeled independent sources can both be stale. A read is
not authorization to purchase; a real effect needs its own current gate.

Related work: Dong, Berti-Equille, Srivastava, Integrating Conflicting Data:
The Role of Source Dependence (VLDB 2009),
https://www.lunadong.com/publication/dependence_vldb.pdf
That work infers copying; this fixture supplies labels and tests what
happens when those labels or freshness assumptions are wrong.
*/
"use strict";
const scenarios = ["clean", "shared-stale", "mislabelled", "second-stale"];
function evaluate(){
 const rows=[];
 for(const regime of scenarios){
  const scores=Object.fromEntries(["endpoints","lineage","direct"].map(k=>[k,{correct:0,wrong:0,hold:0}]));
  for(const truth of [false,true]) for(let mask=0;mask<32;mask++){
   const vals=[0,1,2,3,4].map(i=>Boolean(mask&(1<<i)));
   const evidence=[
    ["mirror-a","catalog",regime==="clean"?truth:!truth],
    ["mirror-b",regime==="mislabelled"?"unknown-copy":"catalog",regime==="clean"?truth:!truth],
    ["warehouse","warehouse",regime==="second-stale"?!truth:truth],
    ["carrier","carrier",truth],
    ["authority","authority",truth]
   ].filter((_,i)=>vals[i]);
   function quorum(group) {
    const byValue=[new Set(),new Set()];
    for(const e of evidence) if(e[0]!=="authority") byValue[Number(e[2])].add(e[group]);
    const a=byValue[0].size>=2,b=byValue[1].size>=2;
    return a===b?null:b;
   }
   const outcomes={endpoints:quorum(0),lineage:quorum(1),direct:evidence.find(e=>e[0]==="authority")?.[2]??null};
   for(const [k,v] of Object.entries(outcomes)) scores[k][v===null?"hold":v===truth?"correct":"wrong"]++;
  }
  rows.push({regime,...scores});
 }
 return rows;
}
const result = evaluate();
if (process.argv.includes("--self-test")) {
  const expected = [
    [[44,0,20],[40,0,24],[32,0,32]],
    [[12,12,40],[16,0,48],[32,0,32]],
    [[12,12,40],[12,12,40],[32,0,32]],
    [[0,32,32],[0,24,40],[32,0,32]]
  ];
  const actual = result.map(row => ["endpoints","lineage","direct"].map(
    p => ["correct","wrong","hold"].map(k => row[p][k])));
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error("Evidence lineage fixture mismatch");
  }
  console.log("Evidence lineage fixture checks passed: 256 cases across 4 regimes.");
} else {
  console.log(JSON.stringify(result, null, 2));
}
