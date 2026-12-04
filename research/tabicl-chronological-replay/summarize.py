"""Check a complete replay matrix and summarize every period and gap."""
import itertools
import json
import statistics as st
import sys
from pathlib import Path

MODELS = ("logistic", "tabicl")
BOUNDARIES = (22000, 28000, 34000)
GAPS = (0, 500)
SEEDS = (None, 17, 23, 47, 89)

def load(paths):
    expected = set(itertools.product(MODELS, BOUNDARIES, GAPS, SEEDS))
    rows = {}
    for path in paths:
        for line in Path(path).read_text().splitlines():
            r = json.loads(line)
            key = (r["model"], r["boundary"], r["gap"], r["seed"])
            if key not in expected or key in rows or r["n"] != 4000:
                raise ValueError(f"unexpected/duplicate result: {key}")
            if not all(0 <= r[f] <= 1 for f in ("prevalence", "average_precision", "brier")):
                raise ValueError(f"invalid metric: {key}")
            rows[key] = r
    if set(rows) != expected:
        raise ValueError(f"incomplete replay: {len(rows)}/{len(expected)}")
    return rows

def summary(rows):
    print("| Boundary | Gap | Model | Positive rate | Recent AP | Uniform AP mean [range] | Recent Brier | Uniform Brier mean | Median seconds |")
    print("|---:|---:|:---|---:|---:|---:|---:|---:|---:|")
    for boundary, gap, model in itertools.product(BOUNDARIES, GAPS, MODELS):
        recent, *uniform = [rows[model, boundary, gap, seed] for seed in SEEDS]
        ap = [r["average_precision"] for r in uniform]
        brier = st.mean(r["brier"] for r in uniform)
        secs = st.median(r["seconds"] for r in [recent, *uniform])
        print(f"| {boundary} | {gap} | {model} | {recent['prevalence']:.3%} | "
              f"{recent['average_precision']:.4f} | {st.mean(ap):.4f} "
              f"[{min(ap):.4f}, {max(ap):.4f}] | {recent['brier']:.4f} | {brier:.4f} | {secs:.2f} |")

if __name__ == "__main__":
    summary(load(sys.argv[1:]))
