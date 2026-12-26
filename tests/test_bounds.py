"""Complementary certificates must describe one current integer problem."""
import io
import json
import tempfile
from contextlib import redirect_stdout
import unittest
from pathlib import Path
from unittest.mock import patch

import xfactor


class Bounds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.input = self.root / "data"
        self.input.write_bytes(b"fixed")
        self.config = dict(verifier=["checker"], evidence_files=["data"], memory=False)
        self.state = dict(id="test", status="active", steps=32, cwd=str(self.root),
                          config=self.config, objective="Minimize weight", history=[], pending=None)

    def packet(self):
        return xfactor.prompt(self.root, self.state)

    def add(self, side, value, *, scope="all routes", status="partial", **fields):
        metric = dict(name="weight", scope=scope, direction="min" if side == "upper" else "max", value=value)
        if side:
            metric["integer_bound"] = side
        check = dict(status=status, detail=f"{side} bound", progress_metric=metric, **fields)
        packet = self.packet()
        with patch.object(xfactor, "invoke", return_value=check):
            xfactor.submit(self.root, self.state, dict(request_id=packet["request_id"], strategy="enumerate",
                                                      claim="candidate", certificate={"n": value}))

    def test_both_directions_preserve_first_strongest_rounded_witness(self):
        self.add("upper", {"numerator": 23, "denominator": 2})
        self.add("lower", {"numerator": 17, "denominator": 2})
        for side, n in [("upper", 11), ("lower", 8), ("lower", 9), ("upper", 13)]:
            self.add(side, n)
            progress = self.packet()["checked_progress"]
            expected = dict(lower=dict(value=9, attempt=2), upper=dict(value=11, attempt=1), gap=2, state="open")
            self.assertEqual(progress["bounds"], expected)
            self.assertEqual(progress["integer_bound"], side)
            self.assertEqual(xfactor.progress_snapshot(self.root)["best_checked"]["bounds"], expected)
        note = xfactor.handoff_note(self.root, self.state)
        for position in (0, 1):
            self.assertIn(f"#/history/{position}/response/certificate", note)
        self.add("lower", 11)
        self.assertEqual(self.packet()["checked_progress"]["bounds"]["state"], "meet")
        self.assertEqual(self.state["status"], "active")
        self.assertIn("objective remains open", xfactor.handoff_note(self.root, self.state))

    def test_contradiction_does_not_close_the_run_even_if_one_checker_says_verified(self):
        self.add("lower", 13)
        self.add("upper", 12, status="verified", verified_claim="Contradiction")
        self.assertEqual(self.state["status"], "active")
        progress = self.packet()["checked_progress"]
        self.assertEqual(progress["bounds"]["state"], "conflict")
        self.assertIsNone(progress["bounds"]["gap"])
        self.assertIn("conflict", xfactor.progress_snapshot(self.root)["next_action"])
        note = xfactor.handoff_note(self.root, self.state)
        self.assertIn("contradict", note)
        self.assertNotIn("verified the original objective", note)

    def test_rejects_incomparable_or_revised_support(self):
        self.add("lower", 3)
        self.add("upper", 10, scope="short routes")
        self.add(None, 5)
        self.add("upper", 9, status="conditional", assumptions=["A"], verified_claim="Nine")
        self.add("lower", 2)
        self.assertIsNone(self.packet()["checked_progress"]["bounds"])
        self.add("upper", 7)
        self.assertIn("bounds", self.packet()["checked_progress"])
        self.state["user_context"] = [dict(after_attempt=6, applies_to_attempt=6, text="Review this route.")]
        self.assertIsNone(self.packet()["checked_progress"]["bounds"])
        self.input.write_bytes(b"corrected")
        self.assertNotIn("checked_progress", self.packet())
        self.add("upper", 6)
        self.assertIsNone(self.packet()["checked_progress"]["bounds"])

    def test_scope_must_match_on_both_sides(self):
        self.add("lower", 6)
        self.add("upper", 8)
        self.add("lower", 4)
        history = self.state["history"]
        history[0]["check"]["verifier_scope"] = "claim"
        self.assertEqual(self.packet()["checked_progress"]["bounds"]["lower"]["value"], 4)
        history[1]["check"]["verifier_scope"] = "claim"
        self.assertIsNone(self.packet()["checked_progress"]["bounds"])

    def test_old_pending_request_is_preserved_until_answered(self):
        self.add("lower", 4)
        self.add("upper", 10)
        self.packet()
        legacy = self.state["pending"]
        legacy["checked_progress"].pop("bounds")
        legacy["guidance"] = "Earlier instruction"
        xfactor.save(self.root / "state.json", self.state)
        before = (self.root / "state.json").read_bytes()
        reopened = self.packet()
        self.assertEqual(reopened["guidance"], legacy["guidance"])
        self.assertNotIn("bounds", reopened["checked_progress"])
        self.assertEqual(before, (self.root / "state.json").read_bytes())
        self.add("lower", 5)
        self.assertEqual(self.packet()["checked_progress"]["bounds"]["gap"], 5)

    def resume(self):
        with redirect_stdout(io.StringIO()) as output:
            xfactor.main(["drive", str(self.root)])
        return json.loads(output.getvalue())

    def recheck_lower(self, number, value):
        receipt = dict(status="partial", detail="Restored lower bound",
                       progress_metric=dict(name="weight", scope="all routes", direction="max",
                                            value=value, integer_bound="lower"))
        response = self.state["history"][number - 1]["response"]
        with patch.object(xfactor, "invoke", return_value=receipt):
            xfactor.recheck_attempt(self.root, self.state, number, response)

    def check_conflict(self):
        self.assertEqual(self.state["status"], "active")
        self.assertIn("contradict", xfactor.handoff_note(self.root, self.state))
        current = xfactor.progress_snapshot(self.root)
        self.assertEqual(current["status"], "active")
        pair = current["best_checked"]["bounds"]
        self.assertEqual(pair["state"], "conflict")
        resumed = self.resume()
        self.assertEqual(resumed["checked_progress"]["bounds"], pair)
        self.assertIn("conflict", resumed["guidance"])
        return resumed

    def test_unscored_success_cannot_hide_a_contradiction(self):
        self.add("lower", 13)
        self.add("upper", 12)
        packet = self.packet()
        with patch.object(xfactor, "invoke", return_value=dict(status="verified", detail="Accepted")):
            xfactor.submit(self.root, self.state, dict(request_id=packet["request_id"], strategy="other",
                                                      claim="success", certificate={"n": 11}))
        self.check_conflict()

    def test_recheck_of_older_independent_result_can_reopen_completed_run(self):
        self.add("lower", 10)
        self.add("upper", 12, status="verified")
        self.assertEqual(self.state["status"], "verified")
        self.recheck_lower(1, 13)
        self.check_conflict()

    def test_refresh_recovers_other_endpoint_even_outside_recent_window(self):
        self.add("lower", 13)
        self.input.write_bytes(b"corrected")
        for n in range(16, 11, -1):
            self.add("upper", n)
        before = self.packet()
        self.assertIsNone(before["checked_progress"]["bounds"])
        self.recheck_lower(1, 13)
        after = self.check_conflict()
        self.assertNotEqual(after["request_id"], before["request_id"])
        self.assertEqual(after["checked_progress"]["bounds"]["lower"]["attempt"], 1)


    def test_legacy_format_does_not_follow_a_refreshed_request(self):
        self.add("lower", 4)
        self.add("upper", 10)
        self.packet()
        prior = self.state["pending"]
        prior["checked_progress"].pop("bounds")
        self.state["user_context"] = [dict(after_attempt=2, applies_to_attempt=1, text="Review the estimate.")]
        self.assertIsNone(self.packet()["checked_progress"]["bounds"])
        self.assertNotEqual(prior["request_id"], self.state["pending"]["request_id"])
