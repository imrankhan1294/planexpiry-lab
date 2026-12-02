import math
import unittest
from replay import H, bands, metrics, radius

class ReplayTests(unittest.TestCase):
    def test_finite_sample_order_statistic(self):
        self.assertEqual(radius(range(19)), 17)
        with self.assertRaises(ValueError):
            radius([0])

    def test_unreleased_demand_does_not_change_the_current_band(self):
        obs = {i*H: 1000 + i%24 + i//168 for i in range(600)}
        t = 580*H
        for lag in (1, 24):
            changed = {h: y if h <= t - (24+lag)*H else y+99999
                       for h, y in obs.items()}
            self.assertEqual(list(bands(obs,[t],lag,100)), list(bands(changed,[t],lag,100)))

    def test_calibration_matches_direct_timestamp_filter(self):
        obs = {i*H: 1000 + (i*i)%139 + (i//24)*3 for i in range(650)}
        targets = [t*H for t in range(560,600)]
        for lag in (1, 24):
            def reference(cutoff, lookback=None):
                values = [abs(y - obs[h-168*H]) for h,y in obs.items()
                          if h-168*H in obs and h <= cutoff and
                          (lookback is None or h > cutoff-lookback)]
                values.sort()
                return values[math.ceil(.9*(len(values)+1))-1]
            for t, center, fixed, rolling in bands(obs,targets,lag,120):
                self.assertEqual(center, obs[t-168*H])
                self.assertEqual(fixed, reference(targets[0]-(24+lag)*H))
                self.assertEqual(rolling, reference(t-(24+lag)*H,120*H))

    def test_metric_boundary_and_streak(self):
        m = metrics([(0, 12, 10, 2), (H,15,10,2), (2*H,13,10,2), (4*H,9,6,2)])
        self.assertEqual(m, {"n":4, "coverage":.25, "mean_width_mw":4,
                             "mean_interval_score_mw":29, "max_consecutive_miss_hours":2})

if __name__ == "__main__":
    unittest.main()
