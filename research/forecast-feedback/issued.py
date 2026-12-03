"""Compare issued PJM forecasts and a weekly baseline at a common cutoff."""
import argparse
from bisect import bisect_right
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from replay import EAST, H, START, STOP, STRESS_STOP, checksum, metrics, radius, read_pjm

WEEK = 168 * H
WINDOW = 28 * 24 * H


def cutoff(end):
    beginning = datetime.fromtimestamp(end - H, EAST)
    previous = beginning.date() - timedelta(days=1)
    return int(datetime(previous.year, previous.month, previous.day, 16,
                        tzinfo=EAST).timestamp())


def utc_seconds(value):
    return int(datetime.strptime(value, "%m/%d/%Y %I:%M:%S %p")
               .replace(tzinfo=timezone.utc).timestamp())


def select_vintages(rows):
    selected, seen = {}, {}
    counts = dict(archive_rows=0, at_or_after_target_start=0,
                  after_cutoff_before_target_start=0)
    for row in rows:
        if row["forecast_area"] != "RTO":
            raise ValueError("expected an RTO-only PJM export")
        issue = utc_seconds(row["evaluated_at_utc"])
        beginning = utc_seconds(row["forecast_hour_beginning_utc"])
        if beginning % H:
            raise ValueError("forecast target is not on an hour boundary")
        end = beginning + H
        mw = int(row["forecast_load_mw"])
        if mw <= 0:
            raise ValueError("nonpositive forecast")
        counts["archive_rows"] += 1
        slots = seen.setdefault(end, {})
        if issue in slots and slots[issue] != mw:
            raise ValueError("conflicting forecasts for the same vintage")
        slots[issue] = mw
        if issue >= beginning:
            counts["at_or_after_target_start"] += 1
        elif issue > cutoff(end):
            counts["after_cutoff_before_target_start"] += 1
        elif end not in selected or issue > selected[end][0]:
            selected[end] = issue, mw
    counts["unique_target_hours"] = len(seen)
    counts["selected_target_hours"] = len(selected)
    return selected, counts


def observed_indices(ordered, end, lag):
    if not 0 <= lag <= 120:
        raise ValueError("expected lag between 0 and 120 hours")
    visible = cutoff(end) - lag * H
    return bisect_right(ordered, visible - WINDOW), bisect_right(ordered, visible)


def evaluate(obs, selected, lag, targets):
    if not targets or any(t not in selected or t not in obs or t-WEEK not in obs
                          for t in targets):
        raise ValueError("incomplete matched evaluation hours")
    ordered = sorted(t for t in selected if t in obs and t - WEEK in obs)
    predictions = {"issued_pjm": lambda t: selected[t][1],
                   "weekly_naive": lambda t: obs[t-WEEK]}
    report = {}
    for name, predict in predictions.items():
        samples = []
        depths = []
        for t in targets:
            lo, hi = observed_indices(ordered, t, lag)
            calibration = [abs(obs[u] - predict(u)) for u in ordered[lo:hi]]
            samples.append((t, obs[t], predict(t), radius(calibration)))
            depths.append(len(calibration))
        report[name] = {}
        for tag, slice_rows in (("jul_aug", samples),
                                ("jul_1_to_3", [row for row in samples if row[0] < STRESS_STOP])):
            if slice_rows:
                summary = metrics(slice_rows)
                summary["hits"] = sum(abs(y-p) <= r for _, y, p, r in slice_rows)
                summary["mae_mw"] = round(sum(abs(y-p) for _, y, p, _ in slice_rows)
                                          / len(slice_rows), 2)
                report[name][tag] = summary
        report[name]["calibration_count_range"] = [min(depths), max(depths)]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast", type=Path)
    parser.add_argument("balance", type=Path, nargs=2)
    args = parser.parse_args()
    with args.forecast.open(encoding="utf-8-sig", newline="") as stream:
        selected, audit = select_vintages(csv.DictReader(stream))
    obs = read_pjm(args.balance)
    targets = list(range(START, STOP, H))
    peak = max((obs[t], t) for t in targets if t < STRESS_STOP)
    t = peak[1]
    print(json.dumps({
        "inputs_sha256": {p.name: checksum(p) for p in [args.forecast, *args.balance]},
        "vintage_audit": audit,
        "eia_event_peak": {"eia_demand_mw": peak[0], "pjm_forecast_mw": selected[t][1],
                           "weekly_naive_mw": obs[t-WEEK],
                           "hour_ending": datetime.fromtimestamp(t, EAST).isoformat(),
                           "forecast_evaluated_at": datetime.fromtimestamp(selected[t][0], EAST).isoformat()},
        "results": {f"lag_{lag}h": evaluate(obs, selected, lag, targets) for lag in (1, 24)}
    }, indent=2))


if __name__ == "__main__":
    main()
