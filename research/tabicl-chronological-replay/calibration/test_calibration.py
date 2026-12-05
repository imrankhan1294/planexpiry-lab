import unittest

import numpy as np

from calibration import END, FINAL, START, fit_shift, logit, report, sigmoid
from replay import contexts


class TestCalibration(unittest.TestCase):
    def test_intercept_matches_calibration_rate(self):
        p = np.array([0, .1, .7, 1])
        rate, shift = fit_shift(p, [0, 0, 1, 0])
        adjusted = sigmoid(logit(p) + shift)
        self.assertAlmostEqual(float(adjusted.mean()), rate, places=12)
        self.assertTrue(np.all(np.diff(adjusted) > 0))

    def test_balanced_context_closed_form(self):
        rate, shift = fit_shift([.5] * 4, [0, 0, 1, 0])
        self.assertAlmostEqual(shift, np.log(rate / (1 - rate)))

    def test_only_history_enters_context(self):
        y = np.arange(START) % 2
        self.assertEqual(len(list(contexts(y, START, 0))), 5)
        for seed, rows in contexts(y, START, 0):
            self.assertLess(rows.max(), START)
        self.assertEqual((FINAL - START, END - FINAL), (4000, 3188))

    def test_bad_calibration_rejected(self):
        for p, y in [([.2, .3], [0, 0]), ([.2, .3], [1, 1]),
                     ([np.nan, .3], [0, 1]), ([.2], [0, 1]), ([.2, 2], [0, 1])]:
            with self.assertRaises(ValueError):
                fit_shift(p, y)

    def test_report_known_scores_and_bins(self):
        m = report(np.array([0, 1]), np.array([.25, .75]))
        self.assertAlmostEqual(m["brier"], .0625)
        self.assertAlmostEqual(m["logloss"], -np.log(.75))
        self.assertEqual(m["ap"], 1)
        self.assertEqual(m["bins"][2]["observed"], 0)
        self.assertEqual(m["bins"][7]["observed"], 1)


if __name__ == "__main__":
    unittest.main()
