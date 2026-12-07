# How much of the forecast failure was the forecast itself?

The [first replay](README.md) used demand from one week earlier as its forecast. This follow-up replaces that baseline with archived PJM forecasts, while giving both methods the same deadline and the same calibration data availability. It asks whether a better point forecast also makes the uncertainty estimates more useful during the July 2026 heat wave.

| Simulated actuals lag | Forecast | July–August MAE | July–August coverage | July 1–3 coverage | July 1–3 average width |
|---|---|---:|---:|---:|---:|
| 1 h | Issued PJM | 3.39 GW | 1,321/1,488 (88.8%) | 58/72 (80.6%) | 12.12 GW |
| 1 h | Weekly baseline | 10.86 GW | 1,357/1,488 (91.2%) | 11/72 (15.3%) | 52.85 GW |
| 24 h | Issued PJM | 3.39 GW | 1,323/1,488 (88.9%) | 57/72 (79.2%) | 11.92 GW |
| 24 h | Weekly baseline | 10.86 GW | 1,352/1,488 (90.9%) | 6/72 (8.3%) | 48.65 GW |

The issued forecasts cut average absolute error by about **69%** across the two months. During the peak window, they covered 58 hours versus 11 with the one-hour lag, even though the bands were about **77% narrower**. The trade-off is visible across the full window: the baseline hit the nominal 90% coverage, and the issued forecasts did not. The issued model’s longest run of misses in the peak slice was nine hours at both tested lags.

## What both forecasts knew

- For each delivery day, take the latest PJM vintage evaluated by **4 p.m. Eastern on the preceding calendar day**. Define the delivery day by the hour beginning, then add one hour in UTC to join the EIA hour-ending series. The 16,560-row export contains 920 records evaluated at or after the target hour began and another 9,016 after the decision cutoff but before the hour started. Neither group can inform that day's forecast.
- The baseline is EIA-reported demand exactly 168 hours before the same target. Both get separate 28-day rolling radii based on the finite-sample 90% quantile of absolute errors and the same simulated 1- or 24-hour delay. As in the original replay, July–August and July 1–3 refer to Eastern **hour-ending labels**. The fixed daily deadline differs from the first replay's 24-hour per-target origin, so compare rows within this table.
- This is a replay against revised **EIA-930 reported demand**, not PJM's demand-response-adjusted outcome. Forecast timestamps come from the archive; availability of EIA actuals is simulated, and evaluation timestamps do not prove delivery to operators. One selected heat wave does not establish a general coverage guarantee.

## Reproduce

Use Python 3.11+ with IANA timezone data. Download the two EIA balance CSVs as in the [first replay](README.md). In [PJM Data Miner’s Historical Load Forecasts](https://dataminer2.pjm.com/feed/load_frcstd_hist/definition), choose Explore Data Set, set forecast-hour-beginning Eastern dates June 1 through August 31, 2026 (inclusive) and Forecast Area RTO, and export CSV as `data/pjm_rto_2026_jun_aug.csv`.

```sh
python3 -m unittest -v
python3 issued.py data/pjm_rto_2026_jun_aug.csv data/Jan_Jun.csv data/Jul_Dec.csv
```

[Results and input hashes](issued-results.json) include counts, error, width, interval score and miss runs. This repository does not provide the input CSVs or individual forecast records. Consult [PJM’s Data Miner terms](https://www.pjm.com/markets-and-operations/etools/data-miner-2) before reusing the source data. Later downloads may differ. For context: [EIA's peak report](https://www.eia.gov/todayinEnergy/detail.php?id=68305), [EIA-930 methods](https://www.eia.gov/electricity/930-content/about.html), and [DistMatch, ICML 2026](https://proceedings.mlr.press/v306/menadjiev26a.html) on adapting conformal prediction under distribution shifts. This replay does not implement DistMatch.
