"""Replay prediction intervals with incomplete, selectively delayed labels."""
import heapq
import json
import math
import random
from collections import deque
from statistics import fmean
from typing import NamedTuple

ALPHA = 0.10
WINDOW = 128
MAX_LAG = 48
WARMUP = 400
DRIFT = 800
END = 1600
SEEDS = tuple(range(24))
POLICIES = ("recent_arrivals", "complete_cohort", "instant_oracle")


class Event(NamedTuple):
    score: float
    arrival: int


def quantile(scores, alpha=ALPHA):
    """Finite-sample split conformal rank, as a replay rule (not a guarantee)."""
    rank = math.ceil((len(scores) + 1) * (1 - alpha))
    return sorted(scores)[rank - 1] if rank <= len(scores) else math.inf


def stream(seed, scenario):
    rng = random.Random(seed)
    scores = [abs(rng.gauss(0, 1)) * (1 if t < DRIFT else 1.8)
              for t in range(END)]
    lags = [MAX_LAG if s > (1 if t < DRIFT else 1.8) * 1.2 else 1
            for t, s in enumerate(scores)]
    if scenario == "shuffled":
        # Preserve the exact lag histogram within each regime.
        for lo, hi in ((0, DRIFT), (DRIFT, END)):
            segment = lags[lo:hi]
            rng.shuffle(segment)
            lags[lo:hi] = segment
    elif scenario != "selective":
        raise ValueError(scenario)
    return [Event(score, t + lag) for t, (score, lag) in enumerate(zip(scores, lags))]


def predict(events, policy, window=WINDOW, max_lag=MAX_LAG):
    """Issue at tick t after processing arrivals stamped <= t."""
    if policy not in POLICIES or min(window, max_lag) < 1:
        raise ValueError("invalid policy, window or lag")
    if any(e.arrival <= t for t, e in enumerate(events)):
        raise ValueError("feedback must arrive after prediction")
    if policy == "complete_cohort" and any(e.arrival - t > max_lag
                                            for t, e in enumerate(events)):
        raise ValueError("the fixture violates the completeness watermark")
    pending = []
    arrived = deque(maxlen=window)
    radius = []
    for t, event in enumerate(events):
        while pending and pending[0][0] <= t:
            _, i = heapq.heappop(pending)
            arrived.append(events[i].score)
        if policy == "recent_arrivals":
            calibration = list(arrived)
        elif policy == "complete_cohort":
            end = max(t - max_lag + 1, 0)
            calibration = [e.score for e in events[max(0, end-window):end]]
        else:  # Counterfactual: all earlier outcomes are available immediately.
            calibration = [e.score for e in events[max(0, t-window):t]]
        radius.append(quantile(calibration))
        heapq.heappush(pending, (event.arrival, t))
    return radius


def evaluate(events, radii, lo, hi):
    pairs = [(e.score, r) for e, r in zip(events[lo:hi], radii[lo:hi])]
    if not all(math.isfinite(r) for _, r in pairs):
        raise ValueError("evaluation must use finite intervals")
    return {
        "coverage": fmean(y <= r for y, r in pairs),
        "width": fmean(2*r for y, r in pairs),
        "interval_score": fmean(2*r + 2/ALPHA*max(y-r, 0) for y, r in pairs),
    }


def benchmark():
    phases = {"before": (WARMUP, DRIFT), "first_48": (DRIFT, DRIFT+48),
              "settled": (DRIFT+200, END)}
    rows = []
    for scenario in ("selective", "shuffled"):
        measurements = {(policy, phase): [] for policy in POLICIES for phase in phases}
        for seed in SEEDS:
            events = stream(seed, scenario)
            for policy in POLICIES:
                widths = predict(events, policy)
                for phase, (lo, hi) in phases.items():
                    measurements[policy, phase].append(evaluate(events, widths, lo, hi))
        for (policy, phase), ms in measurements.items():
            rows.append(dict(scenario=scenario, policy=policy, phase=phase,
                             observations=len(SEEDS)*(phases[phase][1]-phases[phase][0]),
                             **{k: round(fmean(m[k] for m in ms), 6) for k in ms[0]}))
    return rows


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2, allow_nan=False))
