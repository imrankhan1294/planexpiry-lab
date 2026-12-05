# Frozen protocol

Fixed after the first replay but before inspecting the new holdout: retain the five original context draws at boundary 34,000, gap zero, both models, all settings, and the source file checksum. Each model gets the same 128 labels (64 per class) per context, with the same 13 features. Nothing in the final block is used for fitting the classifier or setting the calibration intercept.

- Rows 0–33,999: eligible context history.
- Rows 34,000–37,999: calibration, used for label frequency or intercept fitting.
- Rows 38,000–41,187: held-out evaluation. Secondary evaluation skips its first 500 rows using the same predictions and frozen intercept. This is a row gap, not elapsed time.

Apply both models to the calibration feature block, learn the two shifts, and then predict the final feature block in a separate call (not a concatenation before prediction). Compare raw scores, a prior-odds adjustment from 50% positive context to calibration prevalence, and a fitted intercept that matches average calibrated probabilities to the observed calibration rate. Compare all to the constant calibration rate and report zero as a descriptive baseline.

Metrics are Brier loss, log loss with epsilon 1e-6 clipping, and average precision, plus fixed probability bins, unique score counts and fit/predict wall time. The prior-odds and fitted shifts use logits clipped to the same epsilon; raw Brier and raw average precision use unmodified probabilities. The monotone transformations should not improve ranking except possible ties at the clipping limits. No slope or context tuning on the holdout.
