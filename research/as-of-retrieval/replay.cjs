/* SPDX-License-Identifier: MIT */
'use strict';
const assert = require('node:assert/strict');

const words = (s) => s.toLowerCase().match(/[a-z0-9]+/g) || [];
function lexical(query, docs) {
  const tokens = docs.map(d => words(d.text));
  const avg = tokens.reduce((a, b) => a + b.length, 0) / Math.max(1, docs.length);
  const terms = [...new Set(words(query))];
  return docs.map((doc, i) => {
    const score = terms.reduce((sum, term) => {
      const df = tokens.filter(t => t.includes(term)).length;
      const tf = tokens[i].filter(t => t === term).length;
      return sum + Math.log(1 + (docs.length - df + .5) / (df + .5)) *
        tf * 2.2 / (tf + 1.2 * (.25 + .75 * tokens[i].length / Math.max(1, avg)));
    }, 0);
    return {doc, score};
  }).sort((a,b) => b.score - a.score || (a.doc.id < b.doc.id ? -1 : 1)).map(x => x.doc);
}

const known = (d, q) => d.seen <= q.known;
const applicable = (d, q) => d.key === q.key && d.from <= q.on && q.on < d.until;
function decide(rows) {
  if (!rows.length) return null;
  const latest = Math.max(...rows.map(d => d.from));
  const values = new Set(rows.filter(d => d.from === latest).map(d => d.value));
  return values.size === 1 ? [...values][0] : null;
}

function evaluate(q, k) {
  const ranked = lexical(q.text, q.docs.filter(d => known(d,q)));
  const top = ranked.slice(0,k);
  const matching = ranked.filter(d => d.key === q.key);
  const scoped = ranked.filter(d => applicable(d,q));
  const effectiveFirst = [...scoped].sort((a,b) => b.from-a.from);
  // Distinguish an unknown conflict from an inspected, consistently valued group.
  const frontier = effectiveFirst.filter(d => d.from === effectiveFirst[0]?.from);
  const fresh = [...matching].sort((a,b) => b.seen-a.seen || b.from-a.from);
  return {
    lexical: {value: top[0]?.value ?? null, read: top.length ? 1 : 0},
    newest: {value: fresh[0]?.value ?? null, read: fresh.length ? 1 : 0},
    postfilter: {value: decide(top.filter(d => applicable(d,q))), read: top.length},
    prefilter: {value: decide(scoped.slice(0,k)), read: Math.min(k,scoped.length)},
    effectiveFirst: {value: frontier.length > k ? null : decide(frontier), read: frontier.length > k ? 0 : frontier.length}
  };
}

const domains = [
  ['permit', 'permit application review deadline', 'effective schedule'],
  ['freight', 'freight delivery cold storage limit', 'carrier bulletin'],
  ['campus', 'campus laboratory booking time policy', 'facilities amendment'],
  ['benefit', 'benefit claim submission window', 'policy instruction']
];
const patterns = [
  'current', 'future', 'late', 'wrong-scope', 'expired', 'conflict', 'missing-amendment'
];
function fixture(domain, pattern, n) {
  const [key, query, short] = domain, on = 100 + 2*n, known = on;
  const doc = (id,key,from,until,seen,value,text) => ({id,key,from,until,seen,value,text});
  const old = doc('A',key,on-20,on+20,on-20,'30',query);
  const revised = (id,value='14') => doc(id,key,on-2,on+20,on-1,value,short+' '+key);
  const decoys = Array.from({length:n%5}, (_,i) =>
    doc('D'+i,key+'-other-'+i,on-12,on+20,on-1,'99',query+' revision'));
  const docs = [old,...decoys];
  let gold;
  switch (pattern) {
    case 'current': docs.push(revised('B')); gold='14'; break;
    case 'future': docs.push({...revised('B'),from:on+1}); gold='30'; break;
    case 'late': docs.push({...revised('B'),seen:known+1}); gold='30'; break;
    case 'wrong-scope': docs.push({...revised('B'),key:key+'-other',text:query}); gold='30'; break;
    case 'expired': old.until=on; gold=null; break;
    case 'conflict': docs.push(revised('B'),revised('C','21')); gold=null; break;
    case 'missing-amendment': docs.push({...revised('B'),key:key+'-unknown'}); gold='14'; break;
    default: throw new Error('unknown fixture pattern');
  }
  return {key,text:query,on,known,docs,gold,pattern};
}

function run(domainsToScore, budget) {
  const stats = {};
  const byPattern = {};
  for (const domain of domainsToScore) for (const pattern of patterns) for (let i=0;i<10;i++) {
    const q = fixture(domain,pattern,i);
    for (const [method,{value,read}] of Object.entries(evaluate(q,budget))) {
      const verdict = value === q.gold ? 'correct' : value === null ? 'missed' : 'wrong';
      const s = stats[method] ??= {correct:0,missed:0,wrong:0,answered:0,read:0};
      s[verdict]++; s.answered += Number(value !== null); s.read += read;
      const profile = byPattern[pattern] ??= {};
      const row = profile[method] ??= {correct:0,missed:0,wrong:0};
      row[verdict]++;
    }
  }
  return {budget, cases: domainsToScore.length*patterns.length*10, stats, byPattern};
}

function selfTest() {
  const make = (p,n=0) => fixture(domains[2],p,n);
  const e = (p,k=3,n=0) => evaluate(make(p,n),k);
  assert.equal(e('future').newest.value,'14');
  assert.equal(e('future').prefilter.value,'30');
  assert.equal(e('late').prefilter.value,'30');
  assert.equal(e('expired').prefilter.value,null);
  assert.equal(e('wrong-scope').prefilter.value,'30');
  assert.equal(e('conflict',3).prefilter.value,null);
  assert.notEqual(e('conflict',2).prefilter.value,null);
  assert.equal(e('missing-amendment').prefilter.value,'30');
  assert.equal(e('current',3,4).postfilter.value,'30');
  assert.equal(e('current',3,4).prefilter.value,'14');
  for (const domain of domains) for (const pattern of patterns) for (let i=0;i<10;i++) {
    const q = fixture(domain,pattern,i);
    for (const k of [1,2,3,5]) {
      const rr = evaluate(q,k);
      for (const res of Object.values(rr)) assert.ok(res.read<=k);
      assert.deepEqual(rr,evaluate({...q,docs:[...q.docs].reverse()},k));
    }
  }
  assert.equal(e('conflict',2).effectiveFirst.value,null);
  assert.equal(e('current',1,4).effectiveFirst.value,'14');
  assert.equal(e('missing-amendment').effectiveFirst.value,'30');
  return '13 scenario assertions plus 1,120 budget and order cases passed';
}

function benchmark() {
  return {development:run(domains.slice(0,2),3), held_out:[1,2,3,5].map(k=>run(domains.slice(2),k))};
}
module.exports = {evaluate, fixture, benchmark, selfTest, domains, patterns};
if (require.main === module) {
  if (process.argv.includes('--self-test')) console.log(selfTest());
  else console.log(JSON.stringify(benchmark(),null,2));
}

