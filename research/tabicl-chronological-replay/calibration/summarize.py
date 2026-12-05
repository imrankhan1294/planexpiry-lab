"""Build the published table from the aggregate result ledgers."""
import sys
from statistics import mean, median
from pathlib import Path

from compare_calibration import read

METHODS = (
    ("raw", "Raw"),
    ("prior_odds", "Prior odds"),
    ("fitted_intercept", "Fitted intercept"),
    ("constant", "Previous rate"),
    ("zero", "Zero (diagnostic)"),
)


def summary(files):
    for file in files:
        rows = list(read(Path(file)).values())
        for gap in (0, 500):
            group = [r for r in rows if r["gap"] == gap]
            first = group[0]
            assert len(group) == 5
            print(f'\n**{first["model"]}, gap {gap}**: n={first["n"]:,}, '
                  f'calibration {first["calibration_rate"]:.2%}, '
                  f'holdout {first["prevalence"]:.2%}; median fit + prediction '
                  f'{median(r["seconds"] for r in group):.2f}s.\n')
            print("| Method | Mean Brier | Mean log loss | Mean AP | Wins vs previous rate (Brier) |")
            print("|:--|--:|--:|--:|--:|")
            for key, label in METHODS:
                vals = [r["methods"][key] for r in group]
                metrics = " | ".join(f"{mean(v[m] for v in vals):.4f}" for m in ("brier", "logloss", "ap"))
                wins = sum(v["brier_gain_vs_constant"] > 1e-12 for v in vals)
                print(f"| {label} | {metrics} | {wins}/5 |")


if __name__ == "__main__":
    summary(sys.argv[1:])
