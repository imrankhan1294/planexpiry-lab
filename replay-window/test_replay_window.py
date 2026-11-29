import unittest
from dataclasses import replace
from replay_window import Evidence, Intent, Proof, benchmark, decide, trial


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.intent = Intent()

    def action(self, now=5, proof=Proof.TERMINAL, authorized=True,
               observed=None, evidence_intent=None, intent=None):
        return decide("reconcile", intent or self.intent, observed or self.intent,
                      Evidence(proof, evidence_intent or self.intent), now, authorized)

    def test_ticks(self):
        self.assertEqual(self.action(4, Proof.MISS), "send")
        self.assertEqual(self.action(5, Proof.MISS), "hold")
        self.assertEqual(self.action(7, Proof.MISS), "hold")

    def test_terminal_can_resume(self):
        self.assertEqual(self.action(), "send")
        self.assertEqual(trial("reconcile", 7, Proof.TERMINAL), "clean")

    def test_pending_cannot_resume(self):
        self.assertEqual(self.action(proof=Proof.PENDING), "pending")

    def test_unknown_or_denied_authority(self):
        for authority in (None, False):
            self.assertEqual(self.action(authorized=authority), "hold")

    def test_matching_receipt_closes_without_new_write(self):
        self.assertEqual(self.action(proof=Proof.RECEIPT, authorized=False), "close")

    def test_scope_identity_payload_and_clock_binding(self):
        for key, value in (("scope", "other"), ("request", "job-2"),
                           ("fingerprint", "changed"), ("first", 1), ("expiry", 8)):
            changed = replace(self.intent, **{key: value})
            self.assertEqual(self.action(observed=changed), "hold")
            self.assertEqual(self.action(evidence_intent=changed), "hold")
            self.assertEqual(self.action(proof=Proof.RECEIPT, evidence_intent=changed), "hold")

    def test_unknown_expiry(self):
        intent = replace(self.intent, expiry=None)
        self.assertEqual(self.action(intent=intent, observed=intent, evidence_intent=intent), "hold")

    def test_recovery_does_not_reset_clock(self):
        self.assertEqual(trial("unbounded", 5, Proof.MISS), "duplicate")
        self.assertEqual(trial("reconcile", 5, Proof.MISS), "held")

    def test_each_reconciliation_case(self):
        expected = {
            4: ("clean", "clean", "clean", "pending"),
            5: ("clean", "held", "clean", "pending"),
            7: ("clean", "held", "clean", "pending"),
        }
        for minute, row in expected.items():
            for case, outcome in zip(Proof, row, strict=True):
                with self.subTest(minute=minute, case=case):
                    self.assertEqual(trial("reconcile", minute, case), outcome)

    def test_counts(self):
        self.assertEqual(benchmark(), {
            "unbounded": dict(clean=7, duplicate=2, pending=3),
            "hold": dict(clean=5, held=4, pending=3),
            "reconcile": dict(clean=7, held=2, pending=3),
        })


if __name__ == "__main__":
    unittest.main()
