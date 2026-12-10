# When a forecast dashboard turns green too early

A forecast misses the target. Its outcome reaches the dashboard a day later
than a routine case. If the dashboard divides by the labels it has received,
it can say that the coverage target passed while most of the misses are still
in transit. This experiment follows the [delayed calibration replay](../delay_selection/DELAY_SELECTION.md)
but changes the question: can we **certify** a completed issue-time cohort's
coverage from the evidence available today?

## Run it

Python 3.12, standard library only, no accounts or network.

    python -B -m unittest -v
    python -B coverage_gate.py > rerun.json
    cmp results.json rerun.json

## The monitoring rule

Start with a frozen ledger of N issued predictions, all eligible for this
check. At the audit time, let H be the number observed to land inside their
intervals and M the number observed outside. The lowest possible final
coverage is H/N; the highest is (N−M)/N. Give every unknown outcome a miss
to get the first bound and a hit to get the second. Both bounds are attainable,
so no assumption about why labels are missing can improve them.

At a 90% target, report PASS when the lower bound is at least 90%, FAIL when
the upper bound is below 90%, and PENDING otherwise. The baseline thresholds
H/(H+M) at the same target. A fully observed cohort is the audit oracle, never
available to either rule early. These are exact bounds for one fixed ledger,
not confidence intervals or claims about future forecast coverage.

## Held-out replay

The rules and scenarios are fixed, with no fitted parameters. Each row below
contains 400 synthetic cohorts of 128 predictions, on seeds 1000–1399. The
degraded regime has a 19% underlying miss probability. In the selective scenario,
91% of hits but 12% of misses arrive at tick 1; cumulative arrival reaches 99.5%
of hits and 75% of misses at tick 32. The rest never arrive. The shuffled
control permutes the same arrival slots within each cohort, keeping the truth
and the delay histogram identical. The JSON also includes a full-feedback
control and nominal (6%) and near-threshold (10%) regimes.

| Degraded regime | Labels available | Baseline false passes | Bounded false passes | Bounded correct fails | Bounded pending |
|---|---:|---:|---:|---:|---:|
| Selective, tick 1 | 76.1% | 398 | 0 | 0 | 400 |
| Shuffled, tick 1 | 76.1% | 1 | 0 | 386 | 14 |
| Selective, tick 8 | 86.3% | 333 | 0 | 36 | 363 |
| Selective, tick 32 | 94.8% | 24 | 0 | 372 | 27 |
| Selective, tick 96 | 94.8% | 24 | 0 | 372 | 27 |

399 of 400 degraded cohorts genuinely miss the 90% target. At tick 32 and 96
the bounded rule also correctly passes the one non-failing cohort. Reordering
labels alone changes how much the monitor can establish even when the exact
same share of labels arrives. In the near-threshold selective regime, 166 of
400 cohorts remain undecided at tick 96. If a team needs an answer by then, it
has to retrieve more outcomes or make and defend a missingness assumption.
The bounds do not produce those labels and are not a method for making better
forecasts.

Implementation note: use immutable prediction IDs, a pinned metric definition
and deduplicated authoritative labels before using the rule. This toy replay
does not simulate corrections, changing eligibility, correlated outcomes or
a real alerting SLA. Treat a long-running PENDING as a separate instrumentation
signal rather than averaging it away.

Related research: [Wang and Simeone, Capacity-Constrained Delayed Feedback
for Online Conformal Risk Control](https://arxiv.org/abs/2611.17059) develops
a tracking and inverse-weighting strategy to update prediction sets. This
experiment does neither; it audits already-issued predictions when the
feedback mechanism is not known.
