# An archive changed. Did the forecast targets?

A forecast benchmark can move because the model changed, or because somebody changed the data you score it against. A different archive checksum tells you only that the bytes changed. We checked what actually changed in two snapshots of the same EIA-930 reporting period.

| January–June 2026 balance files | Count |
| --- | ---: |
| Unique balancing-authority × UTC hour-ending keys in both | 260,590 |
| Matching numeric demand targets | 227,925 |
| Demand blank in both | 32,665 |
| Added or removed keys, numeric demand changes, or blank transitions | 0 |
| Rows with any balance-field change | 2,182 |

Every changed balance row was for PSCO, and each changed only in `Sum(Valid DIBAs) (MW)`, an interchange-related field. MISO had 4,330 identical numeric values and 14 blanks. The interchange and subregion CSV members also had different checksums; we did not compare their rows.

**Practical result.** A checksum-only rule would invalidate these inputs. A target-aware rule can reuse demand scores if predictions and the evaluation mask are fixed. For any such predictions, the per-row absolute and squared errors are identical across these two demand snapshots. That does not clear models that used revised features, and it does not say a future snapshot will leave demand unchanged. A feature-aware run should fingerprint its actual feature columns too.

## Reproduce

From this directory, using Python 3.11 or later (standard library only):

```sh
curl -fL 'https://zenodo.org/records/23136434/files/eia930-2026half1.zip?download=1' -o oct.zip
curl -fL 'https://zenodo.org/records/24051903/files/eia930-2026half1.zip?download=1' -o nov.zip
python -m unittest -v
python replay.py
python verify.py
```

The main reader verifies the two published archive checksums and classifies demand on a full outer join. The independent reader keys the raw UTC fields separately, checks raw demand-field agreement on these files, and compares every balance field for the candidate changed rows. Expected aggregate output is in [results.json](results.json). Raw CSVs and individual records are not distributed here.

Source: U.S. Energy Information Administration, [Form EIA-930](https://www.eia.gov/electricity/930-content/about.html), January–June 2026, archived by Catalyst Cooperative on [October 11](https://zenodo.org/records/23136434) and [November 19, 2026](https://zenodo.org/records/24051903). Archive dates establish vintages, not first availability or knowledge at prediction time. [CardinalGrid’s forecast scorecard](https://github.com/cardinalgrid/ba-forecast-scorecard) is related forecast evaluation; this audit asks a different question and does not benchmark a model.
