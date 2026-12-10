import itertools
import unittest
from collections import Counter
from fractions import Fraction

from coverage_gate import Outcome, SCENARIOS, SIZE, evaluate, gate, trace


class CoverageTests(unittest.TestCase):
    def test_exhaustive_missing_completions(self):
        for n in range(1, 9):
            for hits in range(n + 1):
                for misses in range(n + 1 - hits):
                    possible = [Fraction(hits + sum(x), n) for x in
                                itertools.product((False, True), repeat=n-hits-misses)]
                    low, high, verdict = gate(n, hits, misses)
                    self.assertEqual((low, high), (min(possible), max(possible)))
                    for value in possible:
                        if verdict != "pending":
                            self.assertEqual(verdict, "pass" if value >= Fraction(9, 10)
                                             else "fail")

    def test_threshold_equality_passes(self):
        self.assertEqual(gate(100, 90, 10)[2], "pass")
        self.assertEqual(gate(100, 89, 10)[2], "pending")
        self.assertEqual(gate(100, 89, 11)[2], "fail")

    def test_no_observations(self):
        self.assertEqual(evaluate([Outcome(False, 2)], 1),
                         {"observed": "pending", "bounded": "pending", "seen": 0,
                          "low": 0, "high": 1})

    def test_hidden_outcome_does_not_change_audit(self):
        a = [Outcome(True, 1), Outcome(False, 8), Outcome(True, None)]
        b = [Outcome(True, 1), Outcome(True, 8), Outcome(False, None)]
        self.assertEqual(evaluate(a, 7), evaluate(b, 7))
        self.assertNotEqual(evaluate(a, 8), evaluate(b, 8))

    def test_shuffling_keeps_truth_and_delay_counts(self):
        for seed in range(10):
            variants = [trace(seed, .19, s) for s in SCENARIOS]
            self.assertTrue(all(len(c) == SIZE for c in variants))
            self.assertEqual(*[[x.covered for x in c] for c in variants[1:]])
            self.assertEqual(*[Counter(x.arrival for x in c) for c in variants[1:]])
            self.assertTrue(all(evaluate(c, 1)["bounded"] ==
                                evaluate(c, 1)["observed"] for c in variants[:1]))

    def test_bounds_only_tighten(self):
        for scenario in SCENARIOS:
            cohort = trace(1000, .19, scenario)
            audits = [evaluate(cohort, age) for age in range(40)]
            for a, b in zip(audits, audits[1:]):
                self.assertLessEqual(a["low"], b["low"])
                self.assertGreaterEqual(a["high"], b["high"])
                if a["bounded"] != "pending":
                    self.assertEqual(a["bounded"], b["bounded"])

    def test_reject_impossible_counts(self):
        for counts in ((0, 0, 0), (3, 2, 2), (3, -1, 4)):
            with self.assertRaises(ValueError):
                gate(*counts)

    def test_synthetic_false_green(self):
        a = evaluate([Outcome(True, 1)] * 89 + [Outcome(False, 32)] * 11, 1)
        self.assertEqual((a["observed"], a["bounded"]), ("pass", "pending"))
        self.assertEqual(gate(100, 89, 11)[2], "fail")


if __name__ == "__main__":
    unittest.main()
