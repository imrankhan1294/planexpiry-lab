import itertools
import json
import tempfile
import unittest
from pathlib import Path

from summarize import BOUNDARIES, GAPS, MODELS, SEEDS, load

class SummaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.jsonl"
        self.rows = [
            dict(model=m, boundary=b, gap=g, seed=s, n=4000, prevalence=0.1,
                 average_precision=0.2, brier=0.3, seconds=0.0)
            for m,b,g,s in itertools.product(MODELS, BOUNDARIES, GAPS, SEEDS)
        ]

    def put(self, rows):
        self.path.write_text("".join(json.dumps(r) + "\n" for r in rows))

    def test_complete(self):
        self.put(self.rows)
        self.assertEqual(len(load([self.path])), 60)

    def test_reject_missing(self):
        self.put(self.rows[:-1])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            load([self.path])

    def test_reject_duplicates(self):
        self.put(self.rows + self.rows[:1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load([self.path])
