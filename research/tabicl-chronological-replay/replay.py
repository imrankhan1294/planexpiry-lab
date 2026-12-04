import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUM = ["age", "pdays", "previous"]
CAT = ["job", "marital", "education", "default", "housing", "loan",
       "contact", "month", "day_of_week", "poutcome"]
DIGEST = "74adfc578bf77a7ff4bb1ba4a9f8709d9e3c6907342959c2c8416847e0afb4d8"


def contexts(y, boundary, gap):
    limit = boundary - gap
    eligible = [np.flatnonzero(y[:limit] == label) for label in (0, 1)]
    assert all(len(g) >= 64 for g in eligible)
    for seed in (None, 17, 23, 47, 89):
        rng = np.random.default_rng(seed)
        rows = np.sort(np.concatenate([
            g[-64:] if seed is None else rng.choice(g, 64, replace=False)
            for g in eligible
        ]))
        assert len(np.unique(rows)) == 128 and rows[-1] < limit
        assert y[rows].sum() == 64
        yield seed, rows


def estimator(name):
    if name == "logistic":
        return make_pipeline(ColumnTransformer([
            ("num", StandardScaler(), NUM),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)
        ]), LogisticRegression(max_iter=1000))
    from tabicl import TabICLClassifier
    revision = "4dcd344ece2c00be9e831fdd35bed57b5ad83e19"
    filename = "tabicl-classifier-v2-20260212.ckpt"
    expected = "bdc7dbd5e4ff21f8f0456fcf90c6b7cdf72dbea960f2d05b19bec19f9b3d4ed0"
    path = os.getenv("TABICL_CHECKPOINT")
    if not path:
        from huggingface_hub import hf_hub_download
        path = hf_hub_download("jingang/TabICL", filename, revision=revision)
    with open(path, "rb") as file:
        assert hashlib.file_digest(file, "sha256").hexdigest() == expected
    return TabICLClassifier(device="cpu", n_jobs=2, random_state=17,
                             model_path=path, checkpoint_version=filename)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["logistic", "tabicl"])
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--resume-from", type=Path,
                    help="Skip complete full-size rows already recorded in this log.")
    args = ap.parse_args()
    done = set()
    if args.resume_from:
        assert not args.smoke
        for line in args.resume_from.read_text().splitlines():
            if line.startswith("{"):
                record = json.loads(line)
                if record["model"] == args.model and record["n"] == 4000:
                    done.add((record["boundary"], record["gap"], record["seed"]))
    source = Path("bank.csv")
    assert hashlib.sha256(source.read_bytes()).hexdigest() == DIGEST
    data = pd.read_csv(source, sep=";")
    assert data.shape == (41188, 21) and set(data.y) == {"yes", "no"}
    x = data[NUM+CAT]
    y = (data.y == "yes").to_numpy(dtype=int)
    for boundary in (22000, 28000, 34000):
        for gap in (0, 500):
            test = np.arange(boundary, boundary + (400 if args.smoke else 4000))
            assert len(np.unique(y[test])) == 2
            for seed, rows in contexts(y, boundary, gap):
                if (boundary, gap, seed) in done:
                    continue
                model = estimator(args.model)
                start = time.perf_counter()
                model.fit(x.iloc[rows], y[rows])
                pred = model.predict_proba(x.iloc[test])[:, 1]
                seconds = time.perf_counter() - start
                assert np.isfinite(pred).all() and ((pred >= 0)&(pred <= 1)).all()
                print(json.dumps(dict(model=args.model, boundary=boundary, gap=gap,
                    seed=seed, prevalence=y[test].mean(), n=len(test),
                    average_precision=average_precision_score(y[test], pred),
                    brier=brier_score_loss(y[test], pred), seconds=seconds)),
                    flush=True)
                if args.smoke:
                    return


if __name__ == "__main__":
    main()
