# When recalibration meets a moving base rate

Can yesterday’s calibration make an AI model’s scores usable as probabilities today? On this chronological Bank Marketing replay, the positive rate moved from **22.2%** in calibration to **49.4%** in the next 3,188 records. We tested whether two simple adjustments to TabICLv2’s scores could beat a forecast that just reused the calibration rate.

The fitted intercept improved Brier loss versus the raw TabICLv2 score in **3/5** context draws and beat the previous rate in **4/5**. Prior-odds adjustment improved the raw score in **3/5** and beat the previous rate in **4/5**. The unadjusted score beat the previous rate in **4/5**. In the recent-only context, even the fitted intercept had Brier loss **0.389**, compared with **0.324** for the constant. Lower is better. Across all five contexts, the prior-odds adjustment improved TabICLv2’s mean log loss from **0.894 to 0.816**, while adjusted logistic regression had a slightly lower mean Brier loss than adjusted TabICLv2 (**0.281 vs. 0.284**). Which model looks better depends on the error measure.

![Brier improvement over the previous rate for each of five contexts, for logistic regression and TabICLv2.](calibration.svg)

## Setup

- **Same examples:** both models used the exact 128 labeled rows per context from the [first replay](../). Each context was 50% positive by design.
- **Separate blocks:** the next 4,000 rows supplied calibration labels. The final 3,188 rows were scored with fixed adjustments. A 500-row skip is a sensitivity slice of the same predictions.
- **Two adjustments:** prior odds offsets the logits for the difference between the 50% context balance and the calibration rate. The fitted intercept instead shifts logits until their predicted mean matches that calibration rate. See [Saerens et al.](https://pubmed.ncbi.nlm.nih.gov/11747533/) for background on class-prior adjustment; this test does not estimate the future prior or reproduce that paper’s iterative method.

[Fixed protocol](PROTOCOL.md) · [Reproduce the results](METHODS.md) · [Logistic results](logistic.jsonl) · [TabICLv2 results](tabicl.jsonl)

## Held-out results

Brier and log loss score probability quality (lower is better). Average precision (AP) scores ranking (higher is better). Group means summarize the five context draws, not five independent populations. The constant’s AP equals the positive rate in the scored slice. A forecast of zero is included as a diagnostic, not a deployable baseline.


**logistic, gap 0**: n=3,188, calibration 22.20%, holdout 49.44%; median fit + prediction 0.03s.

| Method | Mean Brier | Mean log loss | Mean AP | Wins vs previous rate (Brier) |
|:--|--:|--:|--:|--:|
| Raw | 0.2944 | 0.9018 | 0.6140 | 4/5 |
| Prior odds | 0.2808 | 0.8540 | 0.6140 | 4/5 |
| Fitted intercept | 0.3024 | 0.9722 | 0.6140 | 4/5 |
| Previous rate | 0.3241 | 0.8710 | 0.4944 | 0/5 |
| Zero (diagnostic) | 0.4944 | 6.8298 | 0.4944 | 0/5 |

**logistic, gap 500**: n=2,688, calibration 22.20%, holdout 51.12%; median fit + prediction 0.03s.

| Method | Mean Brier | Mean log loss | Mean AP | Wins vs previous rate (Brier) |
|:--|--:|--:|--:|--:|
| Raw | 0.2860 | 0.8832 | 0.6315 | 4/5 |
| Prior odds | 0.2820 | 0.8626 | 0.6315 | 4/5 |
| Fitted intercept | 0.3089 | 0.9978 | 0.6315 | 4/5 |
| Previous rate | 0.3335 | 0.8920 | 0.5112 | 0/5 |
| Zero (diagnostic) | 0.5112 | 7.0619 | 0.5112 | 0/5 |

**tabicl, gap 0**: n=3,188, calibration 22.20%, holdout 49.44%; median fit + prediction 52.44s.

| Method | Mean Brier | Mean log loss | Mean AP | Wins vs previous rate (Brier) |
|:--|--:|--:|--:|--:|
| Raw | 0.2936 | 0.8936 | 0.6190 | 4/5 |
| Prior odds | 0.2838 | 0.8159 | 0.6190 | 4/5 |
| Fitted intercept | 0.2922 | 0.8841 | 0.6190 | 4/5 |
| Previous rate | 0.3241 | 0.8710 | 0.4944 | 0/5 |
| Zero (diagnostic) | 0.4944 | 6.8298 | 0.4944 | 0/5 |

**tabicl, gap 500**: n=2,688, calibration 22.20%, holdout 51.12%; median fit + prediction 52.44s.

| Method | Mean Brier | Mean log loss | Mean AP | Wins vs previous rate (Brier) |
|:--|--:|--:|--:|--:|
| Raw | 0.2863 | 0.8707 | 0.6353 | 4/5 |
| Prior odds | 0.2853 | 0.8158 | 0.6353 | 4/5 |
| Fitted intercept | 0.2992 | 0.9040 | 0.6353 | 4/5 |
| Previous rate | 0.3335 | 0.8920 | 0.5112 | 0/5 |
| Zero (diagnostic) | 0.5112 | 7.0619 | 0.5112 | 0/5 |

## Reproducibility check

An independent rerun matched all 20 aggregate records exactly, excluding runtime. Twelve unit tests passed across this replay and its parent. Constant baseline scores were also checked against the closed-form formulas.

## What I’d do in practice

Keep the ranking and probability checks separate. An intercept changes probability levels without changing the order, except for potential clipping ties. Before using a score for capacity or pricing, compare it with a recent-rate baseline on a later slice and verify that the labels needed to update the rate actually arrive in time. Even beating a stale baseline need not mean the absolute probabilities are reliable.

This is one dataset in source-file order, with one final evaluation period. We cannot establish when labels would have arrived in production, whether customers are independent, or whether TabICLv2 pretraining saw these data. There is no evidence here that the method generalizes to another workflow. The secondary slice overlaps the primary one. Reported runtime includes model fit and both prediction blocks, not model download; concurrent CPU jobs may affect the wall time.

