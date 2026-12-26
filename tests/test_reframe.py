import hashlib
from pathlib import Path
import tempfile
import unittest

import xfactor


class ReframeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.run = Path(self.directory.name)
        observation = b"commissioning data"
        (self.run / "evidence.txt").write_bytes(observation)
        self.finding = {
            "status": "partial",
            "detail": "first diagnostic",
            "verified_claim": "The log limits the assembly to 48 settings.",
            "compatible_settings": 48,
            "evidence_sha256": {"evidence.txt": hashlib.sha256(observation).hexdigest()},
        }
        self.recall = dict(
            response=dict(strategy="Read the earlier certificate", claim="Recall", tool_call={}),
            check=dict(status="unresolved", detail="Read from the scientific record.",
                       observation_replay=True, observation={"attempt": 1}),
        )

    def packet(self, previous, current, *, intervening=(), **overrides):
        state = self.state(previous, current, intervening=intervening, **overrides)
        return xfactor.prompt(self.run, state)

    def state(self, previous, current, *, intervening=(), **overrides):
        response = {
            "strategy": "Fit the commissioning data",
            "claim": "A nominal setting fits",
            "next_action": "Check the remaining possibilities",
        }
        state = {
            "status": "active",
            "config": {"memory": False},
            "cwd": str(self.run),
            "objective": "Calibrate the assembly",
            "id": "calibration",
            "steps": 4 + len(intervening),
            "pending": None,
            "history": [{"response": response, "check": previous}, *intervening,
                        {"response": response, "check": current}],
        }
        state.update(overrides)
        return state

    def test_reframes_only_a_repeated_checked_result(self):
        current = dict(self.finding, detail="second diagnostic")
        packet = self.packet(self.finding, current)
        self.assertEqual(packet["reframe"]["attempts"], [1, 2])
        self.assertEqual(packet["reframe"]["checked_scope"], current["verified_claim"])
        self.assertEqual(packet["reframe"]["objective"], packet["objective"])
        self.assertEqual(packet["remaining"], 2)

        changes = {
            "verified_claim": "The log limits the assembly to 96 settings.",
            "compatible_settings": 96,
            "status": "conditional",
            "evidence_sha256": {"evidence.txt": hashlib.sha256(b"older data").hexdigest()},
        }
        for field, value in changes.items():
            with self.subTest(field=field):
                previous = dict(self.finding, **{field: value})
                self.assertNotIn("reframe", self.packet(previous, current))

    def test_repeated_exact_metric_uses_its_value_and_preserves_other_checker_fields(self):
        def measured(value, **other):
            metric = dict(name="loss", scope="fixed observations", direction="min", value=value)
            return dict(self.finding, progress_metric=metric, **other)

        half = measured(dict(numerator=1, denominator=2))
        same = measured(dict(numerator=2, denominator=4))
        self.assertIn("reframe", self.packet(half, same))
        self.assertNotIn("reframe", self.packet(half, measured(dict(numerator=1, denominator=3))))
        self.assertNotIn("reframe", self.packet(measured(1, assumptions={"mask": True}),
                                                  measured(1, assumptions={"mask": 1})))

    def test_legacy_findings_keep_exact_equality_rule(self):
        for status in ("partial", "conditional"):
            with self.subTest(status=status):
                check = {"status": status, "detail": "a repeated legacy finding"}
                identical = self.packet(check, dict(check))
                self.assertEqual(identical["reframe"]["checked_scope"], check["detail"])
                self.assertNotIn("reframe", self.packet(check, dict(check, detail="different wording")))

    def test_reframe_preserves_real_attempt_numbers_across_record_reads(self):
        current = dict(self.finding, detail="second diagnostic")
        for reads in (1, 2, 4):
            with self.subTest(reads=reads):
                packet = self.packet(self.finding, current, intervening=[self.recall] * reads)
                self.assertEqual(packet["reframe"]["attempts"], [1, reads + 2])
                self.assertEqual(packet["reframe"]["checked_scope"], current["verified_claim"])
                self.assertEqual(packet["remaining"], 2)

    def test_active_work_and_failed_reads_interrupt_the_comparison(self):
        current = dict(self.finding, detail="second diagnostic")
        new_experiment = dict(self.recall, check=dict(
            status="unresolved", detail="New tool observation.", observation={"reading": 3},
        ))
        failed_read = dict(self.recall, check=dict(
            status="unresolved", detail="Missing earlier observation.", observation_replay=True,
        ))
        research_checkpoint = dict(self.recall, research={"pathway": {"mode": "moonshot"}})
        for barrier in (new_experiment, failed_read, research_checkpoint):
            with self.subTest(barrier=barrier):
                packet = self.packet(self.finding, current, intervening=[barrier, self.recall])
                self.assertNotIn("reframe", packet)

    def test_alternating_checked_outcomes_and_correction(self):
        other = dict(self.finding, verified_claim="The alternative leaves 12 settings.")
        entries = [dict(response=dict(strategy="test", claim="candidate"), check=c)
                   for c in (other, self.finding)]
        state = self.state(self.finding, other, intervening=entries)
        first = xfactor.prompt(self.run, state)
        self.assertEqual(first["reframe"]["attempts"], [1, 2, 3, 4])
        self.assertEqual(first["remaining"], 2)
        state["rechecks"] = [dict(attempt=2, revision=0, check=dict(other, compatible_settings=13))]
        self.assertNotIn("reframe", xfactor.prompt(self.run, state))
        for barrier in (dict(operator_decisions={"test": {"attempt": 2}}),
                        dict(user_context=[dict(after_attempt=3, applies_to_attempt=1, text="Check lens")])):
            self.assertNotIn("reframe", self.packet(self.finding, other, intervening=entries, **barrier))
        (self.run / "evidence.txt").write_bytes(b"recalibrated")
        self.assertNotIn("reframe", self.packet(self.finding, other, intervening=entries))

    def test_operator_choice_interrupts_the_comparison(self):
        current = dict(self.finding, detail="second diagnostic")
        for decision_attempt in (1, 2):
            with self.subTest(decision_attempt=decision_attempt):
                packet = self.packet(self.finding, current, intervening=[self.recall],
                                     operator_decisions={"choice": {"attempt": decision_attempt}})
                self.assertNotIn("reframe", packet)

    def test_recall_does_not_hide_changed_or_missing_evidence(self):
        changed_statement = dict(self.finding, verified_claim="A different checked statement.")
        packet = self.packet(self.finding, changed_statement, intervening=[self.recall])
        self.assertNotIn("reframe", packet)
        old_evidence = {"evidence.txt": hashlib.sha256(b"older data").hexdigest()}
        packet = self.packet(dict(self.finding, evidence_sha256=old_evidence), self.finding,
                             intervening=[self.recall])
        self.assertNotIn("reframe", packet)
        (self.run / "evidence.txt").unlink()
        packet = self.packet(self.finding, self.finding, intervening=[self.recall])
        self.assertNotIn("reframe", packet)

    def test_pending_reframe_refreshes_when_older_check_is_revised(self):
        state = self.state(self.finding, self.finding, intervening=[self.recall] * 4)
        before = xfactor.prompt(self.run, state)
        self.assertEqual(before["reframe"]["attempts"], [1, 6])
        state["rechecks"] = [dict(attempt=1, revision=0,
                                  check=dict(self.finding, compatible_settings=96))]
        after = xfactor.prompt(self.run, state)
        self.assertEqual(before["previous"], after["previous"])
        self.assertEqual(before["earlier"], after["earlier"])
        self.assertNotEqual(before["request_id"], after["request_id"])
        self.assertNotIn("reframe", after)


if __name__ == "__main__":
    unittest.main()
