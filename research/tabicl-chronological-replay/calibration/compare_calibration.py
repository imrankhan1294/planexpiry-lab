"""Compare two result ledgers, ignoring wall time only."""
import argparse
import json
from math import isclose, log
from pathlib import Path

SEEDS = (None, 17, 23, 47, 89)
GAPS = (0, 500)
METHODS = {"constant", "fitted_intercept", "prior_odds", "raw", "zero"}


def read(path):
    rows = {}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        key = r["model"], r["seed"], r["gap"]
        assert key not in rows and set(r["methods"]) == METHODS, key
        rows[key] = r
        n, q, p = r["n"], r["prevalence"], r["calibration_rate"]
        assert n == 3188 - r["gap"]
        c = r["methods"]["constant"]
        # The TabICLv2 constant inherits float32 prediction precision.
        assert isclose(c["brier"], q * (1 - p)**2 + (1 - q) * p**2, abs_tol=1e-7)
        assert isclose(c["logloss"], -q * log(p) - (1 - q) * log(1 - p), abs_tol=1e-7)
        assert isclose(c["ap"], q, abs_tol=1e-12)
        assert isclose(r["methods"]["zero"]["brier"], q, abs_tol=1e-7)
        for m in r["methods"].values():
            assert sum(b["n"] for b in m["bins"]) == n
            assert isclose(sum(b["n"] * b.get("observed", 0) for b in m["bins"]) / n, q, abs_tol=1e-12)
    models = {k[0] for k in rows}
    assert models and set(rows) == {(m, s, g) for m in models for s in SEEDS for g in GAPS}
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("first", type=Path)
    ap.add_argument("second", type=Path)
    a = ap.parse_args()
    first, second = read(a.first), read(a.second)
    assert first.keys() == second.keys()

    for key, row in first.items():
        kept = lambda row: {k: v for k, v in row.items() if k != "seconds"}
        assert kept(row) == kept(second[key]), key
    print(f"Verified {len(first)} aggregate rows, excluding wall time.")


if __name__ == "__main__":
    main()
