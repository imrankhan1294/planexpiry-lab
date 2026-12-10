"""Audit a fixed prediction cohort when outcome labels arrive selectively."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
import json
import random

TARGET = Fraction(9, 10)
SIZE = 128
CHECKS = (1, 8, 32, 96)
SEEDS = tuple(range(1000, 1400))
REGIMES = {"nominal": .06, "near_threshold": .10, "degraded": .19}
SCENARIOS = ("complete", "selective", "shuffled")


@dataclass(frozen=True)
class Outcome:
    covered: bool
    arrival: int | None


def gate(total, hits, misses, target=TARGET):
    """Work with integer counts; missing outcomes are not labeled losses."""
    if total <= 0 or min(hits, misses) < 0 or hits + misses > total:
        raise ValueError("invalid cohort counts")
    if not 0 < target <= 1:
        raise ValueError("target must be in (0, 1]")
    low = Fraction(hits, total)
    high = Fraction(total - misses, total)
    verdict = "pass" if low >= target else "fail" if high < target else "pending"
    return low, high, verdict


def evaluate(cohort, age):
    """No use of future labels; all intervals were issued before age zero."""
    visible = [x.covered for x in cohort if x.arrival is not None and x.arrival <= age]
    hits = sum(visible)
    low, high, verdict = gate(len(cohort), hits, len(visible) - hits)
    observed = "pending" if not visible else (
        "pass" if Fraction(hits, len(visible)) >= TARGET else "fail"
    )
    return {"observed": observed, "bounded": verdict,
            "seen": len(visible), "low": low, "high": high}


def trace(seed, miss_rate, scenario):
    """Generate matched cohorts; only the delayed label assignment changes."""
    if scenario not in SCENARIOS:
        raise ValueError("unknown scenario")
    rng = random.Random(seed)
    truth = [rng.random() >= miss_rate for _ in range(SIZE)]
    delays = []
    for hit in truth:
        u = rng.random()
        if hit:
            delays.append(1 if u < .91 else 8 if u < .985 else 32 if u < .995 else None)
        else:
            delays.append(1 if u < .12 else 8 if u < .35 else 32 if u < .75 else None)
    if scenario == "complete":
        delays = [1] * SIZE
    if scenario == "shuffled":
        rng.shuffle(delays)
    return [Outcome(hit, delay) for hit, delay in zip(truth, delays, strict=True)]


def run():
    rows = []
    for regime, miss_rate in REGIMES.items():
        for scenario in SCENARIOS:
            cohorts = [trace(seed, miss_rate, scenario) for seed in SEEDS]
            truth = ["pass" if Fraction(sum(x.covered for x in c), len(c)) >= TARGET
                     else "fail" for c in cohorts]
            for age in CHECKS:
                audits = [evaluate(c, age) for c in cohorts]
                row = {"regime": regime, "scenario": scenario, "age": age,
                       "cohorts": len(cohorts), "oracle_fail": truth.count("fail"),
                       "label_fraction": round(sum(a["seen"] for a in audits) /
                                               (len(cohorts) * SIZE), 6),
                       "mean_bound_width": round(float(sum(a["high"] - a["low"]
                                                            for a in audits) /
                                                       len(cohorts)), 6)}
                for rule in ("observed", "bounded"):
                    pairs = Counter((a[rule], t) for a, t in zip(audits, truth, strict=True))
                    row[rule] = {
                        "false_pass": pairs["pass", "fail"],
                        "false_fail": pairs["fail", "pass"],
                        "true_pass": pairs["pass", "pass"],
                        "true_fail": pairs["fail", "fail"],
                        "pending": pairs["pending", "pass"] + pairs["pending", "fail"],
                    }
                rows.append(row)
    return {"target": str(TARGET), "cohort_size": SIZE, "seed_range": [SEEDS[0], SEEDS[-1]],
            "regime_miss_probabilities": REGIMES, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
