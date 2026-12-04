import unittest
import numpy as np
from replay import contexts, CAT, NUM


class ReplayTests(unittest.TestCase):
    def test_arms_have_exact_quotas_and_temporal_gap(self):
        labels = np.array([0, 1] * 500)
        for seed, rows in contexts(labels, 800, 50):
            self.assertEqual(len(rows), 128)
            self.assertEqual(labels[rows].sum(), 64)
            self.assertTrue(np.all(np.diff(rows) > 0))
            self.assertLess(rows[-1], 750)
            if seed is None:
                np.testing.assert_array_equal(rows, np.arange(622, 750))

    def test_ineligible_history_fails(self):
        with self.assertRaises(AssertionError):
            list(contexts(np.zeros(1000, dtype=int), 800, 50))

    def test_features_exclude_target_and_current_outcomes(self):
        self.assertFalse({'y', 'duration', 'campaign'}.intersection(NUM + CAT))
        self.assertEqual(len(set(NUM + CAT)), 13)

    def test_seeds_are_reproducible(self):
        labels = np.array([0, 1] * 500)
        for (_, a), (_, b) in zip(contexts(labels, 800, 0), contexts(labels, 800, 0)):
            np.testing.assert_array_equal(a, b)


if __name__ == "__main__":
    unittest.main()
