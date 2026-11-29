"""An offline replay policy comparison. No external service is contacted."""
from collections import Counter
from dataclasses import dataclass, replace
from enum import Enum
from itertools import product


@dataclass(frozen=True)
class Intent:
    scope: str = "fictional-print-shop"
    request: str = "job-1"
    fingerprint: str = "one-demo-poster-v1"
    first: int = 0
    expiry: int | None = 5


class Proof(Enum):
    RECEIPT = "matching receipt"
    MISS = "stale index miss"
    TERMINAL = "terminal nonacceptance"
    PENDING = "in flight"


@dataclass(frozen=True)
class Evidence:
    proof: Proof
    intent: Intent


def decide(policy, intent, observed, evidence, now, authorized):
    """Pure policy: no effect count, provider state or lookup oracle."""
    if policy not in ("unbounded", "hold", "reconcile"):
        raise ValueError("unknown replay policy")
    if intent != observed:
        return "hold"
    if evidence.intent != intent:
        return "hold"
    if evidence.proof is Proof.RECEIPT:
        return "close"
    if evidence.proof is Proof.PENDING:
        return "pending"
    if authorized is not True or now < intent.first:
        return "hold"
    if policy == "unbounded":
        return "send"
    if intent.expiry is None or intent.expiry <= intent.first:
        return "hold"
    if now < intent.expiry:
        return "send"
    if policy == "reconcile" and evidence.proof is Proof.TERMINAL:
        return "send"
    return "hold"


def trial(policy, now, scenario):
    # Ground truth and index are separate. An empty result must not serve as
    # proof of absence. A terminal result here guarantees no late commit.
    old_effects = int(scenario in (Proof.RECEIPT, Proof.MISS))
    durable = Intent()
    recovered = replace(durable)
    move = decide(policy, recovered, durable, Evidence(scenario, durable), now, True)
    # Provider prunes exactly at expiry in this model, not a vendor promise.
    dedup_hit = old_effects and now < durable.expiry
    effects = old_effects + int(move == "send" and not dedup_hit)
    if effects > 1:
        return "duplicate"
    if move == "pending":
        return "pending"
    if move == "hold":
        return "held"
    return "clean" if effects == 1 else "failed"


def benchmark():
    return {
        policy: Counter(trial(policy, minute, case)
                        for minute, case in product((4, 5, 7), Proof))
        for policy in ("unbounded", "hold", "reconcile")
    }


if __name__ == "__main__":
    import json
    print(json.dumps(benchmark(), sort_keys=True, indent=2))
