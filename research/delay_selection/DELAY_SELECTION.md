# When the biggest forecast errors arrive last

A monitoring stack can have the same delay histogram on two days and behave
differently. It matters whether long delays fall on the easy cases or on the
large misses. This synthetic replay changes that relationship without changing
the errors or the number of delayed labels.

## Reproduce

From this directory, with Python 3.12 and no dependencies:

```sh
python delay_selection.py > rerun.json
cmp rerun.json delay_selection_results.json
python -m unittest -v test_delay_selection
```

We generated 24 paired streams of 1,600 absolute Gaussian forecast errors each.
At tick 800 the error scale jumps from 1 to 1.8. In the selective stream,
errors greater than 1.2 times the current scale arrive 48 ticks later; the
rest arrive one tick later. The control shuffles those same delays within
each regime, preserving the exact histogram per seed and regime. The forecasts,
residuals and drift time are identical between arms. Neither live calibration
policy sees the drift time or the size of an error before its label arrives.

All policies use the same 90% finite-sample score rank on up to 128 values.
Recent arrivals uses feedback arrival order. Complete cohort takes the most
recent 128 issue-time scores known complete under a 48-tick delay bound.
Instant oracle uses the last 128 issue-time scores with immediate access to
past outcomes. That oracle is a timing counterfactual, not a deployable option.
Each issued interval is scored against the eventual outcome.

## First 48 ticks after the jump

| Policy and delays | Coverage | Mean width | Mean interval score (lower is better) |
|---|---:|---:|---:|
| Recent arrivals, selective | 66.4% | 3.56 | 9.91 |
| Recent arrivals, shuffled | 70.4% | 3.85 | 9.37 |
| Complete cohort, either arm | 64.1% | 3.35 | 10.43 |
| Instant oracle, either arm | 71.9% | 4.04 | 9.08 |

Each row covers 1,152 predictions from 24 runs. The complete cohort removes
selection by construction but reacts later and did worse than the live
recent-arrival rule in this window. The recent-arrival rule lost about four
coverage points when large errors arrived later, despite an unchanged delay
histogram. Even immediate feedback did not restore 90% coverage immediately
after drift. On settled selective data, all three covered roughly 90.5%–90.7%.

Practical implication: retain both issue and label-arrival timestamps. Compare
coverage by time since a shift, and track label completeness separately from
lag. A complete cohort is a useful comparison only when completeness is
actually known. This is a deliberately stylized simulation: no production
claims, no missing-forever labels, and no finite-time coverage guarantee under
drift. The 48-tick window and other settings were fixed for this demonstration;
there is no sweep or claim that these values are optimal.

Background: [Gibbs and Candès, Adaptive Conformal Inference Under Distribution Shift](https://arxiv.org/abs/2106.00170)
and the [delayed-feedback conformal preprint](https://arxiv.org/abs/2609.07251).
This replay isolates outcome-dependent arrival order; it does not implement
their adaptive algorithms or establish a new coverage theorem.
