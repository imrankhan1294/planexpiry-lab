"""Frozen chronological calibration experiment; outputs aggregate metrics only."""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss
from replay import CAT, DIGEST, NUM, contexts, estimator

EPS = 1e-6
START, FINAL, END = 34000, 38000, 41188


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p) - np.log1p(-p)


def sigmoid(x):
    return np.exp(-np.logaddexp(0, -x))


def fit_shift(p, y):
    p, y = np.asarray(p), np.asarray(y)
    if p.shape != y.shape or not p.size or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)) or not np.isin(y, [0, 1]).all():
        raise ValueError("Expected aligned finite probabilities and binary labels.")
    rate = float(y.mean())
    if not 0 < rate < 1:
        raise ValueError("Calibration needs both classes.")
    z = logit(p)
    center = np.log(rate / (1 - rate))
    lo, hi = center - z.max(), center - z.min()
    for _ in range(60):
        mid = (lo + hi) / 2
        if sigmoid(z + mid).mean() < rate:
            lo = mid
        else:
            hi = mid
    return rate, (lo + hi) / 2


def report(y, p):
    bins = np.minimum(9, (10 * p).astype(int))
    return dict(
        brier=brier_score_loss(y, p),
        logloss=log_loss(y, np.clip(p, EPS, 1 - EPS), labels=[0, 1]),
        ap=average_precision_score(y, p),
        unique=len(np.unique(p)),
        bins=[dict(n=int(t.sum()), mean_p=float(p[t].mean()), observed=float(y[t].mean()))
              if (t := bins == i).any() else dict(n=0) for i in range(10)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["logistic", "tabicl"])
    ap.add_argument("--data", type=Path, default=Path("bank.csv"))
    args = ap.parse_args()
    if hashlib.sha256(args.data.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Source checksum mismatch.")
    data = pd.read_csv(args.data, sep=";")
    if len(data) != END or set(data.y) != {"yes", "no"}:
        raise ValueError("Unexpected dataset.")
    x = data[NUM + CAT]
    history = (data.y.iloc[:START] == "yes").to_numpy(dtype=int)
    yc = (data.y.iloc[START:FINAL] == "yes").to_numpy(dtype=int)
    for seed, rows in contexts(history, START, 0):
        model = estimator(args.model)
        started = time.perf_counter()
        model.fit(x.iloc[rows], history[rows])
        p_cal = model.predict_proba(x.iloc[START:FINAL])[:, 1]
        rate, shift = fit_shift(p_cal, yc)
        p = model.predict_proba(x.iloc[FINAL:END])[:, 1]
        if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
            raise ValueError("Invalid holdout probabilities.")
        z = logit(p)
        predictions = dict(raw=p, prior_odds=sigmoid(z + np.log(rate / (1-rate))),
                           fitted_intercept=sigmoid(z + shift), constant=np.full_like(p, rate),
                           zero=np.zeros_like(p))
        seconds = time.perf_counter() - started
        for gap in (0, 500):
            y = (data.y.iloc[FINAL+gap:END] == "yes").to_numpy(dtype=int)
            scored = {k: report(y, v[gap:]) for k, v in predictions.items()}
            for d in scored.values():
                d["brier_gain_vs_constant"] = scored["constant"]["brier"] - d["brier"]
                d["logloss_gain_vs_constant"] = scored["constant"]["logloss"] - d["logloss"]
            print(json.dumps(dict(model=args.model, seed=seed, gap=gap, n=len(y),
                prevalence=float(y.mean()), calibration_rate=rate, shift=float(shift),
                seconds=seconds, methods=scored), sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
