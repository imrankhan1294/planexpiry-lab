# TabICLv2 under chronological drift

This experiment asks whether the newest labeled rows are a better context than a sample of older rows for a classifier ranking a later batch. It uses the public Bank Marketing dataset as a reproducible stand-in for a queue of prospects, not as a recommendation engine or a claim about business outcomes.

[TabICLv2 (ICML 2026)](https://proceedings.mlr.press/v306/qu26a.html) uses labeled table rows as inference context. The paper's general benchmark results are separate from this replay. Here both TabICLv2 and a regularized logistic regression get the same 128 rows for each condition, 64 from each class. The [frozen protocol](PROTOCOL.md) defines the row-order splits before evaluation. No thresholds or hyperparameters are selected from the evaluation rows.

## Reproduce

Measured with Python 3.12 and CPU PyTorch 2.9.1. On Linux use the [official CPU wheels](https://pytorch.org/get-started/locally/). Obtain the original data from the [UCI Bank Marketing dataset](https://archive.ics.uci.edu/dataset/222/bank%2Bmarket), crediting S. Moro, P. Cortez and P. Rita. Extract `bank-additional-full.csv` from `bank-additional.zip` and copy it to `bank.csv` unchanged. Do not sort or shuffle it. The script verifies its SHA-256. The pinned weights come from the [authors' checkpoint repository](https://huggingface.co/jingang/TabICL/tree/4dcd344ece2c00be9e831fdd35bed57b5ad83e19) and are also checked by SHA-256.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.9.1+cpu'
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python -m unittest -v test_replay test_summary
python replay.py logistic > logistic.local.jsonl
python replay.py tabicl > tabicl.local.jsonl
python summarize.py logistic.local.jsonl tabicl.local.jsonl
```

Average precision (AP) measures ranking quality, with the positive rate as the rough random-ranking baseline. Higher is better. Brier loss measures squared probability error; lower is better. Training contexts are artificially balanced, so the raw probabilities are not calibrated to the live prevalence. The four uniform draws estimate sensitivity to context selection, not a confidence interval. There are three disjoint evaluation blocks, not 12,000 independent customers. We cannot verify customer independence, when labels would have arrived, or absence of benchmark exposure during pretraining. The gap is measured in rows, not elapsed time. CPU runtime is fit plus prediction, with checkpoint download excluded; hardware and cache conditions can change timings.
