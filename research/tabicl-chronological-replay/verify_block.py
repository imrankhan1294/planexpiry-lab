"""Independent one-block repeat using the frozen data and context helpers."""
import argparse
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss
from replay import CAT, DIGEST, NUM, contexts, estimator

p = argparse.ArgumentParser()
p.add_argument("boundary", type=int, choices=(22000, 28000, 34000))
p.add_argument("gap", type=int, choices=(0, 500))
args = p.parse_args()
source = Path("bank.csv")
assert hashlib.sha256(source.read_bytes()).hexdigest() == DIGEST
data = pd.read_csv(source, sep=";")
X = data[NUM+CAT]
Y = (data.y == "yes").to_numpy(dtype=int)
test = np.arange(args.boundary, args.boundary+4000)
for seed, rows in contexts(Y,args.boundary,args.gap):
    m = estimator("tabicl")
    start = time.perf_counter()
    m.fit(X.iloc[rows],Y[rows])
    pred = m.predict_proba(X.iloc[test])[:,1]
    assert np.isfinite(pred).all() and ((pred >= 0)&(pred <= 1)).all()
    print(json.dumps(dict(model="tabicl",boundary=args.boundary,gap=args.gap,
        seed=seed,n=len(test),prevalence=Y[test].mean(),seconds=time.perf_counter()-start,
        average_precision=average_precision_score(Y[test],pred),brier=brier_score_loss(Y[test],pred))),flush=True)
