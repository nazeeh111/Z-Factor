"""Negative controls on the same five-level witness as the public demonstration."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest

DEMO = Path(__file__).resolve().parents[1]/"examples/thermal"
VERIFY = runpy.run_path(str(DEMO/"check.py"))["verify"]


class ThermalWitness(unittest.TestCase):
    def test_controls(self):
        request = dict(objective=(DEMO/"objective.txt").read_text(),
                       response=json.loads((DEMO/"answer.json").read_text()))
        self.assertEqual(VERIFY(request)["status"], "verified")
        self.assertEqual(VERIFY(dict(request, objective="Prove optimality"))["status"], "unresolved")
        for field, i, bad, reason in [
            ("roots", 1, "1", "Energy order"),
            ("mode", 2, "0", "not centered"),
            ("edges", 1, "2", "Eigenvector"),
            # This edge has zero mode difference. The eigenpair still works.
            ("edges", 9, "1", "Threshold"),
            ("edges", 9, "100000000", "Threshold"),
            ("edges", 0, "NaN", "fraction strings"),
        ]:
            with self.subTest(field=field, index=i, bad=bad):
                changed = deepcopy(request)
                changed["response"]["certificate"][field][i] = bad
                receipt = VERIFY(changed)
                self.assertEqual(receipt["status"], "unresolved")
                self.assertIn(reason, receipt["detail"])
