"""Check the outcome and cost reconstruction on invented receipts, with no model calls."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis import compare, decode
from freeze import order
from scoring import FIELDS

TRUTH = {k: k for k in FIELDS}
HIT = dict(events=2, elapsed=30, submitted=TRUTH, attained="best", profile="payoffs")
MISS = dict(HIT, elapsed=300, submitted={"best": "best"})
LOG = [dict(kind="launch", elapsed=2, category="command"), dict(kind="exit", elapsed=9, code=0, cpu=2, wall=7)]


class Protocol(unittest.TestCase):
    def test_assignment_and_case_swaps(self):
        plan = order()
        self.assertEqual(len({r["id"] for r in plan}), 96)
        for i in range(0, 96, 4):
            quartet = plan[i:i+4]
            self.assertEqual(len({(r["case"], r["repeat"]) for r in quartet}), 1)
            self.assertEqual(len({r["arm"] for r in quartet}), 4)
        one = [dict(r, success=r["arm"] == "current") for r in plan]
        self.assertEqual(compare(one, "native")["two_sided"], 2/4096)
        zero = [dict(r, success=True) for r in plan]
        self.assertEqual(compare(zero, "native")["two_sided"], 1)

    def test_missing_or_lost_result_stays_charged(self):
        missing = dict(events=[], snapshots=[], closed=None, invalid=True)
        result = decode(TRUTH, missing)
        self.assertEqual((result["wall"], result["cpu"], result["success"]), (720, 45, False))
        lost = dict(events=LOG, snapshots=[HIT, MISS], closed=None)
        result = decode(TRUTH, lost)
        self.assertEqual((result["early"], result["first"], result["success"]), (True, 30, False))
        self.assertFalse(result["finished"])
        with self.assertRaises(ValueError):
            decode(TRUTH, dict(lost, snapshots=[dict(HIT, elapsed=721)]))
        with self.assertRaises(ValueError):
            decode(TRUTH, dict(lost, events=[LOG[0], dict(LOG[1], cpu=46)]))

    def test_borrowed_value_and_incompatible_scope_fail(self):
        for invalid in (dict(HIT, attained="other"), dict(HIT, profile="wrong"),
                        dict(HIT, submitted=dict(TRUTH, retained="wrong"))):
            record = dict(events=LOG, snapshots=[invalid], closed=None)
            self.assertFalse(decode(TRUTH, record)["success"])


if __name__ == "__main__":
    unittest.main()
