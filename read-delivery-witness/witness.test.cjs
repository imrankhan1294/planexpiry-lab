'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {run,DEFAULT,scenarios,score,factorial}=require('./witness.cjs');
for(const [name,input,truth] of scenarios) test(name,()=>{
  const emissions=[];
  const result=run({...DEFAULT,...input},true,(destination,rows)=>emissions.push({destination,rows}));
  assert.equal(result.outcome,truth==='valid'?'deliver':truth==='initial reject'?'reject':'hold');
  assert.equal(result.checks,truth==='initial reject'?1:2);
  assert.equal(emissions.length,truth==='valid'?1:0);
  if(emissions.length) {
    assert.equal(emissions[0].destination,DEFAULT.destination);
    assert.deepEqual(emissions[0].rows,input.empty?[]:['fictional-valued-row']);
  }
  assert.deepEqual(Object.keys(result).sort(),['checks','outcome']);
});
test('independent timing and routing grid',()=>{
  const cases=factorial();
  assert.equal(cases.length,64);
  assert.equal(new Set(cases.map(c=>c[0])).size,64);
  assert.deepEqual(score(cases,false),{valid:4,invalid:44,unknown:16,hold:0,reject:0,checks:64,rows:32});
  assert.deepEqual(score(cases,true),{valid:4,invalid:0,unknown:0,hold:60,reject:0,checks:128,rows:2});
});
