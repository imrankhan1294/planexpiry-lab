# Do newer examples make TabICLv2 better?

Not reliably in this chronological replay. I gave TabICLv2 and logistic regression the same 128 labeled rows, then asked them to rank the next 4,000 records. For each of three disjoint blocks, I compared the latest balanced set against four equally sized samples from the eligible history. Giving either model newer rows helped in the first block and hurt in the next two in the primary, no-gap comparison.

The effect was largest in the last block: TabICLv2 fell from **0.315** mean average precision with the history samples to **0.235** with only recent rows. Logistic regression fell from **0.310** to **0.225**. On the first block, recent logistic regression reached **0.088** versus TabICLv2's **0.050**. On the last block with uniform context, TabICLv2's **0.315** narrowly beat logistic regression's **0.310**. A model upgrade didn't remove the need to choose the training window carefully.

![Recent minus historical-context average precision for both models across the three test blocks.](recency.svg)

The first block had a 5.25% positive rate; the last had 22.2%. Both models were fit or conditioned on 50% positive contexts, so do not interpret their scores as calibrated conversion probabilities. In the first block the recent contexts improved ranking while worsening the raw probabilities. This split between ranking and probability accuracy is why the report shows both metrics.

[Protocol, data and commands](METHODS.md) · [Logistic run records](logistic.jsonl) · [TabICLv2 run records](tabicl.jsonl)

## Results

The 500-row gap changes the middle block for TabICLv2: recent context then beats the uniform mean, **0.166 vs 0.143**. The last block still favors uniform context, **0.280 vs 0.205**. On this CPU, logistic regression took about **0.02 seconds** per run; median TabICLv2 times across the six settings were roughly **27–43 seconds**. Those measurements are wall times across the recorded runs, not a controlled hardware throughput comparison.

| Boundary | Gap | Model | Positive rate | Recent AP | Uniform AP mean [range] | Recent Brier | Uniform Brier mean | Median seconds |
|---:|---:|:---|---:|---:|---:|---:|---:|---:|
| 22000 | 0 | logistic | 5.250% | 0.0880 | 0.0457 [0.0437, 0.0482] | 0.6714 | 0.3637 | 0.02 |
| 22000 | 0 | tabicl | 5.250% | 0.0498 | 0.0456 [0.0431, 0.0498] | 0.7645 | 0.3510 | 27.63 |
| 22000 | 500 | logistic | 5.250% | 0.0656 | 0.0485 [0.0463, 0.0508] | 0.6202 | 0.3770 | 0.02 |
| 22000 | 500 | tabicl | 5.250% | 0.0628 | 0.0472 [0.0433, 0.0516] | 0.7198 | 0.3367 | 27.01 |
| 28000 | 0 | logistic | 14.525% | 0.1338 | 0.1523 [0.1296, 0.1713] | 0.1704 | 0.2753 | 0.02 |
| 28000 | 0 | tabicl | 14.525% | 0.1382 | 0.1424 [0.1290, 0.1610] | 0.1616 | 0.2426 | 38.76 |
| 28000 | 500 | logistic | 14.525% | 0.1549 | 0.1631 [0.1305, 0.1888] | 0.5285 | 0.2867 | 0.02 |
| 28000 | 500 | tabicl | 14.525% | 0.1660 | 0.1435 [0.1269, 0.1713] | 0.4261 | 0.2522 | 40.63 |
| 34000 | 0 | logistic | 22.200% | 0.2251 | 0.3104 [0.3033, 0.3166] | 0.4338 | 0.3279 | 0.02 |
| 34000 | 0 | tabicl | 22.200% | 0.2349 | 0.3146 [0.2920, 0.3251] | 0.6443 | 0.2785 | 43.31 |
| 34000 | 500 | logistic | 22.200% | 0.2216 | 0.3094 [0.2261, 0.3501] | 0.5050 | 0.2817 | 0.02 |
| 34000 | 500 | tabicl | 22.200% | 0.2053 | 0.2799 [0.2400, 0.3394] | 0.6673 | 0.2633 | 36.08 |

## Reproducibility check

All 60 planned conditions are present and seven tests passed. A second run matched all 30 logistic scores exactly, excluding timing. Independently recomputing all 15 no-gap TabICLv2 conditions changed average precision by at most 0.00000283 and Brier loss by at most 0.00000072. The reported rankings and rounded headline results did not change. The 500-row gap is a sensitivity check, not a second dataset.

## Follow-up: probability calibration

[The held-out calibration replay](calibration/) compares two fixed adjustments against raw scores and the previous positive rate on 3,188 later rows.
