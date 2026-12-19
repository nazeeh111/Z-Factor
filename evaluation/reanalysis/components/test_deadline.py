"""A timeout must retain both an early answer and a replacement that lost the result."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import trial
from integrity import validate_receipt
from scoring import FIELDS


class Deadline(unittest.TestCase):
    def setUp(self):
        self.target = {k: f"{i:064x}" for i, k in enumerate(FIELDS)}
        start = dict(events=2, elapsed=2, size=40, commitment="a"*64,
                     submitted={"witness": self.target["witness"]},
                     attained=self.target["best"], profile=self.target["payoffs"])
        hit = dict(start, events=4, elapsed=30, size=230, commitment="b"*64, submitted=dict(self.target))
        lost = dict(events=6, elapsed=45, size=0, commitment="c"*64, submitted={})
        events = []
        for t in (0, 28, 43, 50):
            events.append(dict(kind="launch", elapsed=t, category="other", tool="python3"))
            events.append(dict(kind="exit", elapsed=t+1, code=0, forced=False, cpu=.1, wall=1))
        events[-1].update(elapsed=240, forced=True, code=124)
        self.record = dict(events=events, snapshots=[start, hit, lost], closed=None)

    def test_required_saves_before_a_timeout(self):
        row = self.record
        validate_receipt(self.target, row, 240)
        outcome = trial(self.target, row)
        self.assertEqual((outcome["first"], outcome["lost"], outcome["wall"], outcome["cpu"]),
                         (30, True, 240, 45))
        for i in range(3):
            bad = deepcopy(row)
            del bad["snapshots"][i]
            with self.assertRaises(ValueError):
                validate_receipt(self.target, bad, 240)

    def test_deadline_straddles_last_save(self):
        row = self.record
        row["events"] = row["events"][:6]
        row["snapshots"].pop()
        row["events"][-1]["elapsed"] = 239.99
        row["late"] = [dict(events=6, elapsed=240.01)]
        validate_receipt(self.target, row, 240)
        self.assertTrue(trial(self.target, row)["success"])
        row["late"][0]["elapsed"] = 240
        with self.assertRaises(ValueError):
            validate_receipt(self.target, row, 240)

    def test_bad_receipts_and_extraneous_metadata(self):
        for field, value in (("size", 0), ("profile", "1"*64), ("commitment", "a"*64)):
            bad = deepcopy(self.record)
            bad["snapshots"][1][field] = value
            with self.assertRaises(ValueError):
                validate_receipt(self.target, bad, 240)
        for where in (self.record["events"][0], self.record):
            where["extra"] = "do not export"
            with self.assertRaises(ValueError):
                validate_receipt(self.target, self.record, 240)
            del where["extra"]


if __name__ == "__main__":
    unittest.main()
