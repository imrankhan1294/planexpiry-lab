"""PJM interval replay with publication-lag-constrained calibration."""
import argparse
import bisect
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

H = 3600
EAST = ZoneInfo("America/New_York")
START = int(datetime(2026, 7, 1, tzinfo=EAST).timestamp())
STOP = int(datetime(2026, 9, 1, tzinfo=EAST).timestamp())
STRESS_STOP = int(datetime(2026, 7, 4, tzinfo=EAST).timestamp())
ALPHA = .10

def read_pjm(paths):
    obs = {}
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8-sig") as stream:
            rows = csv.DictReader(stream)
            for row in rows:
                if row["Balancing Authority"] != "PJM" or not row["Demand (MW)"]:
                    continue
                t = int(datetime.strptime(row["UTC Time at End of Hour"],
                                         "%m/%d/%Y %I:%M:%S %p")
                        .replace(tzinfo=timezone.utc).timestamp())
                value = int(row["Demand (MW)"])
                if t in obs or value <= 0:
                    raise ValueError(f"duplicate timestamp or nonpositive demand: {t}")
                obs[t] = value
    return obs

def radius(residuals, alpha=ALPHA):
    n = len(residuals)
    k = math.ceil((n + 1) * (1 - alpha))
    if not 1 <= k <= n:
        raise ValueError("insufficient calibration")
    return sorted(residuals)[k - 1]

def bands(obs, targets, lag_hours, rolling_hours=28*24):
    """Issue hour-ending forecasts 24h before the target, with weekly naive centers."""
    if not targets or not 0 <= lag_hours <= 144:
        raise ValueError("no targets or lag exceeds age of weekly baseline at origin")
    ordered = sorted(obs)
    first_origin = targets[0] - 24*H
    lag = lag_hours*H
    eligible_t = [t for t in ordered if t-168*H in obs]
    # Precompute only indices. Do not read residual values until eligible.
    def visible(lo, hi):
        return [abs(obs[t] - obs[t-168*H]) for t in eligible_t[lo:hi]]
    fixed_n = bisect.bisect_right(eligible_t, first_origin - lag)
    fixed_r = radius(visible(0, fixed_n))
    for t in targets:
        origin = t - 24*H
        cutoff = origin - lag
        end = bisect.bisect_right(eligible_t, cutoff)
        begin = bisect.bisect_right(eligible_t, cutoff - rolling_hours*H)
        rr = radius(visible(begin, end))
        center = obs[t - 168*H]
        yield t, center, fixed_r, rr

def metrics(samples):
    if not samples:
        raise ValueError("empty evaluation slice")
    hits = misses = streak = 0
    total_width = total_score = 0
    prev = None
    for t, y, center, r in samples:
        lo, hi = center-r, center+r
        distance = max(lo-y, y-hi, 0)
        hits += distance == 0
        streak = (streak if prev == t-H else 0) + 1 if distance else 0
        misses = max(misses, streak)
        total_width += hi-lo
        total_score += hi-lo + 2/ALPHA*distance
        prev = t
    n = len(samples)
    return dict(n=n, coverage=round(hits/n, 4),
                mean_width_mw=round(total_width/n, 1),
                mean_interval_score_mw=round(total_score/n, 1),
                max_consecutive_miss_hours=misses)

def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("balance", nargs=2, type=Path)
    args = ap.parse_args()
    obs = read_pjm(args.balance)
    targets = list(range(START, STOP, H))
    if any(t not in obs or t-168*H not in obs for t in targets):
        raise ValueError("missing target or corresponding weekly seasonal-lag observations")
    peak = max((obs[t], t) for t in targets if t < STRESS_STOP)
    report = {"inputs": {p.name: checksum(p)
                        for p in args.balance},
              "stress_peak_mw": peak[0],
              "stress_peak_local_hour_ending": datetime.fromtimestamp(peak[1], EAST).isoformat(),
              "results": {}}
    for lag in (1, 24):
        b = list(bands(obs, targets, lag))
        result = {}
        for method, col in (("fixed",2),("rolling_28d",3)):
            samples = [(row[0], obs[row[0]], row[1], row[col]) for row in b]
            result[method] = {
                "jul_aug": metrics(samples),
                "jul_1_through_3_local_hour_ending": metrics([s for s in samples if s[0]<STRESS_STOP])
            }
        report["results"][f"lag_{lag}h"] = result
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
