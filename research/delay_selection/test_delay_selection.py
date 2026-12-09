import math
import unittest
from collections import Counter

from delay_selection import DRIFT, Event, benchmark, evaluate, predict, quantile, stream


class ReplayTests(unittest.TestCase):
    def test_rank_is_finite_sample_and_inclusive(self):
        self.assertEqual(quantile(list(range(1, 10))), 9)
        self.assertTrue(math.isinf(quantile([1, 2])))
        self.assertEqual(evaluate([Event(2, 1)], [2], 0, 1)["coverage"], 1)

    def test_late_score_cannot_change_earlier_predictions(self):
        original = [Event(i+1, i+1) for i in range(90)]
        original[35] = Event(1, 55)
        changed = original.copy()
        changed[35] = Event(1e6, 55)
        for policy in ("recent_arrivals", "complete_cohort"):
            self.assertEqual(predict(original, policy, 24, 20)[:55],
                             predict(changed, policy, 24, 20)[:55])

    def test_exact_time_label_is_available_for_prediction(self):
        events = [Event(1, t+1) for t in range(30)]
        events[0] = Event(99, 14)
        self.assertEqual(predict(events, "recent_arrivals", 9)[13:15], [1, 99])

    def test_maturity_watermark_is_checked(self):
        with self.assertRaisesRegex(ValueError, "completeness"):
            predict([Event(1, 5)], "complete_cohort", max_lag=4)

    def test_control_preserves_scores_and_delay_histograms(self):
        a, b = stream(2, "selective"), stream(2, "shuffled")
        self.assertEqual([x.score for x in a], [x.score for x in b])
        for lo, hi in ((0, DRIFT), (DRIFT, len(a))):
            self.assertEqual(Counter(a[i].arrival-i for i in range(lo, hi)),
                             Counter(b[i].arrival-i for i in range(lo, hi)))

    def test_known_interval_score(self):
        result = evaluate([Event(3, 1)], [2], 0, 1)
        self.assertEqual(result, {"coverage": 0, "width": 4, "interval_score": 24})

    def test_counterfactual_invariant_to_timestamp_shuffle(self):
        rows = benchmark()
        self.assertEqual(len(rows), 18)
        for policy in ("complete_cohort", "instant_oracle"):
            matches = [{k:v for k,v in r.items() if k != "scenario"}
                       for r in rows if r["policy"] == policy]
            self.assertEqual(matches[:3], matches[3:])


if __name__ == "__main__":
    unittest.main()
