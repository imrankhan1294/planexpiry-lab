# When a 90% forecast interval misses for two days

On July 2, 2026, PJM demand reached 162,648 MW at the hour ending 6 p.m. Eastern in the EIA-930 data. That agrees with [EIA’s rounded 162.6 GW figure](https://www.eia.gov/todayinEnergy/detail.php?id=68305). This replay asks whether rolling 90% prediction intervals adjust quickly enough during that event.

Both intervals wrap the same seasonal-naive forecast: predict demand 24 hours ahead using the observation 168 hours before the target. The fixed radius uses residuals available at the first July forecast origin; the rolling radius uses the last 28 days of eligible residuals. Each radius uses the finite-sample conformal quantile of absolute errors. An actual is eligible only when its hour-ending timestamp plus the simulated publication lag is at or before the origin. This is not a guarantee of 90% coverage on dependent or shifted demand.

| Actuals lag | Interval | July–August coverage | July 1–3 coverage | Peak-window miss streak | July–August avg. width | July–August interval score |
|---|---|---:|---:|---:|---:|---:|
| 1 h | Fixed | 86.22% | 2.78% | 55 h | 39.90 GW | 65.61 GW |
| 1 h | Rolling | 91.13% | 13.89% | 51 h | 49.98 GW | 63.71 GW |
| 24 h | Fixed | 86.09% | 2.78% | 55 h | 39.77 GW | 65.66 GW |
| 24 h | Rolling | 90.86% | 9.72% | 52 h | 50.25 GW | 65.87 GW |

Across 1,488 hours, rolling intervals met the nominal target. Across the 72-hour event slice, they missed most observations for both lags. With a full day of reporting delay, rolling intervals were wider across July–August and scored slightly worse than fixed intervals despite higher coverage. Lower interval score is better; it penalizes both width and misses.

## Run it

Python 3.11+ with system IANA timezone data. No third-party Python dependencies.

```sh
mkdir -p data
base=https://www.eia.gov/electricity/gridmonitor/sixMonthFiles
curl -fL "$base/EIA930_BALANCE_2026_Jan_Jun.csv" -o data/Jan_Jun.csv
curl -fL "$base/EIA930_BALANCE_2026_Jul_Dec.csv" -o data/Jul_Dec.csv
python3 -m unittest -v
python3 replay.py data/Jan_Jun.csv data/Jul_Dec.csv
```

The December 2 snapshot hashes are in `results.json`. The EIA files are mutable, so a newer snapshot can differ. Only raw reported `Demand (MW)` is used, never the day-ahead forecast field. The evaluation is July 1 00:00 to September 1 00:00 Eastern, exclusive of the end, keyed to hour-ending timestamps; July 1 00:00 to July 4 00:00 is the event slice. This is a revised-data replay with simulated—not archived observed—release times. The event was selected because EIA documented the peak. There is no counterfactual weather control, and one event with a weak point forecast does not measure general conformal performance.

Recent context: [DistMatch, ICML 2026](https://proceedings.mlr.press/v306/menadjiev26a.html) studies sequential conformal prediction when distributions change. [Wang and Hyndman’s working paper](https://robjhyndman.com/publications/cpts.html) studies conformal prediction with delayed errors for multistep forecasts. This replay compares two simpler baselines; it does not implement either paper. See [EIA data and revisions](https://www.eia.gov/electricity/930-content/about.html).

## Follow-up: forecasts that were actually issued

[The archived-vintage replay](ISSUED_FORECASTS.md) compares PJM's published forecasts with the weekly baseline at the same previous-day decision cutoff.
