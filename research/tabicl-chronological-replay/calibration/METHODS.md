# Reproduce

From the parent [experiment directory](../), follow the [original environment and data setup](../METHODS.md), including the pinned TabICLv2 checkpoint and bank.csv checksum. Run from that parent directory (the benchmark scripts import the existing replay helpers):

```bash
export PYTHONPATH="${PWD}${PYTHONPATH:+:${PYTHONPATH}}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python -m unittest discover -s calibration -p 'test_*.py' -v
for model in logistic tabicl; do
  python calibration/calibration.py "$model" > "$model.calibration.local.jsonl"
  python calibration/compare_calibration.py "calibration/$model.jsonl" "$model.calibration.local.jsonl"
done
```

The comparison ignores runtime but requires the remaining aggregate records to match. Small software/hardware numerical differences can change results at the last digit; the published independent rerun used the same container and pinned dependencies. Row-level predictions, labels and model weights are not in this report.

Generate the published result table with `python calibration/summarize.py calibration/logistic.jsonl calibration/tabicl.jsonl`. Fixed bins and per-context differences are in the JSONL files.

The prior-odds correction is only a heuristic here. Converting odds by class prevalence would require a model calibrated to its source distribution and stable class-conditional features. This experiment does not assume either condition holds.
