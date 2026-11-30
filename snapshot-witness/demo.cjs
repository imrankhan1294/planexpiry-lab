'use strict';

function snapshotWitness(args, log) {
  'use strict';
  const scopes = ['A', 'B', 'C', 'D'];
  const records = (mask) => scopes.filter((_, i) => (mask & (1 << i)) !== 0);
  function provider(oldMask, newMask, fault) {
    let calls = 0;
    return {
      get calls() { return calls; },
      // Endpoint reports unresolved exceptions only, sorted by ID. An expired
      // continuation may be rejected, or silently resume against the new list.
      page(offset) {
        const call = calls++;
        const live = fault === 'expired' ? call > 1 : call > 0;
        if (call === 1 && fault === 'expired') return { status: 410 };
        if (call === 1 && fault === 'outage') return { status: 503 };
        const items = records(live ? newMask : oldMask);
        const revision = (fault === 'opaque' && !live) ? null : (live ? 2 : 1);
        return { status: 200, revision, items: items.slice(offset, offset + 1),
          next: offset + 1 < items.length ? offset + 1 : null };
      }
    };
  }
  function decide(api, policy, budget = 6) {
    let id, offset = 0, seen = [], restarted = false;
    while (api.calls < budget) {
      const p = api.page(offset);
      if (p.status !== 200) {
        if (p.status === 410 && policy === 'splice') continue;
        if (p.status !== 410 || policy !== 'restart' || restarted)
          return { verdict: 'hold', reason: `http-${p.status}` };
        offset = 0; id = undefined; seen = []; restarted = true; continue;
      }
      if (policy !== 'splice') {
        if (p.revision == null) return { verdict: 'hold', reason: 'no-snapshot-id' };
        if (id !== undefined && p.revision !== id) {
          if (policy !== 'restart' || restarted)
            return { verdict: 'hold', reason: 'snapshot-changed' };
          offset = 0; id = undefined; seen = []; restarted = true; continue;
        }
        id = p.revision;
      }
      seen.push(...p.items);
      if (p.next === null)
        return { verdict: seen.length === 0 ? 'clear' : 'exceptions',
          revision: p.revision, ids: [...new Set(seen)].sort() };
      if (!Number.isInteger(p.next) || p.next <= offset)
        return { verdict: 'hold', reason: 'cursor-not-advancing' };
      offset = p.next;
    }
    return { verdict: 'hold', reason: 'budget' };
  }
  // Stable fixtures are the development set. The held-out grid moves through
  // every nontrivial list revision whose first page has a continuation.
  function evaluate() {
    const result = {};
    const policies = ['splice', 'hold', 'restart'];
    for (const set of ['stable', 'shifted']) {
      result[set] = Object.fromEntries(policies.map(p => [p,
        { exact: 0, wrong: 0, held: 0, calls: 0 }]));
      for (let a = 0; a < 16; a++) for (let b = 0; b < 16; b++) {
        if (set === 'stable' ? a !== b : (a === b || records(a).length < 2)) continue;
        for (const fault of set === 'stable' ? ['stable'] : ['none', 'expired', 'outage', 'opaque'])
          for (const policy of policies) {
            // Stable providers do not advance revision during the scan.
            const mock = provider(a, b, fault);
            const api = fault === 'stable' ? {
              get calls() { return mock.calls; },
              page(offset) { return { ...mock.page(offset), revision: 1 }; }
            } : mock;
            const d = decide(api, policy);
            const s = result[set][policy];
            s.calls += api.calls;
            if (d.verdict === 'hold') s.held++;
            else {
              // Independent oracle: check exactly one membership bit per ID,
              // and require a verdict consistent with the authoritative rows.
              const mask = d.revision === 1 ? a : b;
              const membershipOK = scopes.every((x, i) =>
                d.ids.includes(x) === Boolean(mask & (1 << i)));
              const verdictOK = d.verdict === (mask === 0 ? 'clear' : 'exceptions');
              s[membershipOK && verdictOK ? 'exact' : 'wrong']++;
            }
          }
      }
    }
    return result;
  }
  function check(condition, name) { if (!condition) throw new Error(name); }
  const results = evaluate();
  if (args.includes('--self-test')) {
    const wrong = decide(provider(6, 3, 'none'), 'splice');
    check(wrong.ids.join('') === 'B', 'splice loses earlier insertion A');
    const restarted = decide(provider(6, 3, 'none'), 'restart');
    check(restarted.ids.join('') === 'AB' && restarted.revision === 2, 'restart discards the old prefix');
    check(decide(provider(6, 3, 'expired'), 'restart').ids.join('') === 'AB', 'restart handles a 410');
    check(decide(provider(6, 3, 'expired'), 'hold').reason === 'http-410', 'fail closed on expiration');
    check(decide(provider(6, 3, 'outage'), 'restart').reason === 'http-503', 'do not assume absence on outage');
    check(decide(provider(6, 3, 'opaque'), 'restart').reason === 'no-snapshot-id', 'opaque pages cannot prove completeness');
    check(decide(provider(15, 7, 'none'), 'restart', 3).reason === 'budget', 'restart obeys request ceiling');
    const malformed = { calls: 0, page() { this.calls++; return {status:200, revision:1, items:[], next:0}; } };
    check(decide(malformed, 'restart').reason === 'cursor-not-advancing', 'malformed cursor stops');
    check(Object.values(results.stable).every(s => s.exact === 16 && s.wrong === 0), 'stable oracle');
    check(Object.values(results.shifted).every(s => s.exact+s.wrong+s.held === 660), 'held-out grid accounting');
    check(results.shifted.restart.wrong === 0 && results.shifted.restart.exact > results.shifted.hold.exact,
      'held-out restart gains exact reports without wrong reports');
  }
  log(JSON.stringify(results, null, 2));
  return results;
}

if (require.main === module) snapshotWitness(process.argv.slice(2), console.log);
module.exports = { snapshotWitness };
