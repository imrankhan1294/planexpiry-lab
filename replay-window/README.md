# When the replay window expires

A print shop might have accepted an agent's poster order even if the acknowledgment never arrived. If the shop forgets the original request key, retrying with the **same** key can now print another poster.

Run this model with Python 3.10+. It uses only the standard library and never connects to a real provider.

    cd replay-window
    python3 -B replay_window.py
    python3 -B -m unittest -v

## Same job, three retry policies

Each policy sees the same persisted intent (shop, request key, payload fingerprint, original tick and expiry), the same authorization snapshot at the mock dispatch boundary, and the same evidence. The fixture crosses three clock ticks (4, 5, 7; the shop prunes at 5) with four reports: a matching receipt, an empty stale index, terminal nonacceptance, and a request still in flight. The simulation scores actual poster effects separately from the policy's evidence.

| Strategy | Clean completions | Duplicate effects | Held | In flight |
| --- | ---: | ---: | ---: | ---: |
| Retry the old key without an expiry check | 7 | 2 | 0 | 3 |
| Stop replaying at expiry | 5 | 0 | 4 | 3 |
| Reconcile at expiry | 7 | 0 | 2 | 3 |

All three close on a matching receipt and leave known in-flight work alone. The reconciliation policy resumes after expiry only with a matching terminal result that guarantees the old attempt cannot later commit. An index miss cannot make that guarantee. At expiry or later the guarded policy still holds both stale-index misses, even though the original poster already exists in the simulation. A held or pending case is not counted as a clean completion.

The model varies replay timing, not reliability rates. It assumes trustworthy evidence bound to the exact operation and a mock dispatch boundary with current authorization. It models restart as recovery of an immutable intent, not a real process crash. It does not cover concurrent recovery workers, evidence corruption, clock drift, or providers with no way to prove terminal nonacceptance. Those cases need stronger provider-side guarantees or manual reconciliation.

Related provider docs: [Stripe API v1 retries and key retention](https://docs.stripe.com/error-low-level#idempotency), [webhook delivery retries](https://docs.stripe.com/webhooks#automatic-retries), and [search freshness](https://docs.stripe.com/search#data-freshness). These are different clocks and do not imply that any Stripe endpoint provides the terminal proof assumed in this model.
