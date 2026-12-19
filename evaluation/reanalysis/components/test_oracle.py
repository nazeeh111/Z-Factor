"""Corner cases and a public strict gap for the standby problem."""
from pathlib import Path
import sys

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]

import unittest
from itertools import combinations
from random import Random

from test_reader import _direct_value, example

import oracle


def exhaustive(family, rows):
    """Use public direct nominal formulas, then try all three repairs per triple."""
    items = {r["id"]: r for r in rows if sum(x >= 100 for x in r["readings"]) >= 3}
    eligible = sorted(items)
    scores = {
        frozenset(s): _direct_value(family, [items[i]["data"] for i in s])
        for s in combinations(eligible, 6)
        if sum(items[i]["cost"] for i in s) <= 29
    }
    nominal = max(scores.values())
    first = min(sorted(s) for s, value in scores.items() if value == nominal)
    best = relaxed = -1
    for s, value in scores.items():
        outside = sorted(set(eligible) - s)
        keep = [s.difference(lost) for lost in combinations(sorted(s), 2)]

        by_pair = {
            p: [scores.get(k.union(p), 0) for k in keep]
            for p in combinations(outside, 2)
        }
        unrestricted = list(map(max, zip(*by_pair.values())))
        relaxed = max(relaxed, min(value, *unrestricted))
        for h in combinations(outside, 3):
            a, b, c = (by_pair[p] for p in combinations(h, 2))
            losses = list(map(max, a, b, c))
            guarantee = min(value, *losses)
            if guarantee > best:
                best, winners = guarantee, []
            if guarantee == best:
                winners.append((sorted(s) + list(h), losses))
    witness, trace = min(winners)
    return {
        "eligible": eligible, "nominal": nominal, "retained": True,
        "best": best, "witness": witness, "ties": len(winners), "payoffs": trace,
    }, first, relaxed


class StandbyTests(unittest.TestCase):
    def test_complete_public_examples(self):
        for family in ("trees", "optics", "flow"):
            with self.subTest(family=family):
                rows = example(family)
                answer, first, _ = exhaustive(family, rows)
                self.assertEqual(oracle.solve(family, rows, first[::-1]), (answer, first))
                evaluate = oracle.checker(family, rows)
                self.assertEqual(evaluate(answer["witness"]), (answer["best"], answer["payoffs"]))

    def test_three_standbys_bind_and_no_loss_binds(self):
        rows = example("optics")
        random = Random(0)
        for row in rows:
            row["data"] = [random.randrange(-15, 16) for _ in range(3)]
        expected, first, relaxed = exhaustive("optics", rows)
        self.assertEqual(oracle.solve("optics", rows, first), (expected, first))
        self.assertEqual((expected["best"], expected["ties"], relaxed), (274372964, 4, 281171791))
        self.assertLess(expected["best"], min(expected["payoffs"]))

    def test_zero_nominal_all_tied(self):
        rows = example("optics", [2] * 18)
        for row in rows:
            row["data"] = [0, 0, 0]
        previous = [0, 1, 3, 4, 5, 8]
        answer, first = oracle.solve("optics", rows, previous)
        self.assertIs(answer["retained"], True)
        self.assertEqual(first, [0, 1, 3, 4, 5, 6])
        self.assertEqual(answer["witness"], first + [8, 9, 10])
        self.assertEqual(answer["ties"], 3003 * 56)
        self.assertEqual(answer["best"], 0)
        self.assertEqual(answer["payoffs"], [0] * 15)
        for old in ([], [False] + previous[1:], [0, 1, 3, 4, 5, 7]):
            self.assertIs(oracle.solve("optics", rows, old)[0]["retained"], False)

    def test_budget_boundary_no_repair_and_no_design(self):
        rows = example("trees", [4, 5, 7, 5, 5, 5, 5] + [7] * 11)
        answer, first = oracle.solve("trees", rows, [])
        self.assertGreater(answer["nominal"], 0)
        self.assertEqual(answer["ties"], 56)
        self.assertEqual(answer["witness"], first + [8, 9, 10])
        self.assertEqual(oracle.checker("trees", rows)(first + [12, 13, 17]), (0, [0] * 15))
        with self.assertRaisesRegex(ValueError, "no feasible"):
            oracle.solve("trees", example("trees", [5] * 18), [])

    def test_repair_cost_excludes_losses_and_unused_standby(self):
        rows = example("flow", [4] + [5] * 9 + [7] * 8)
        points = {r["id"]: r["data"] for r in rows}
        s = [0, 1, 3, 4, 5, 6]
        # Losing ID 0 leaves cost 20, too much even for the two cheapest.
        # Every other loss leaves 19, so only the pair (8, 9) fits, exactly.
        expected = [0] * 5 + [
            _direct_value("flow", [points[i] for i in s + [8, 9] if i not in lost])
            for lost in combinations(s[1:], 2)
        ]
        self.assertGreater(min(expected[5:]), 0)
        self.assertEqual(oracle.checker("flow", rows)(s + [8, 9, 10]), (0, expected))

    def test_invalid_witnesses(self):
        evaluate = oracle.checker("flow", example("flow"))
        s, h = [0, 1, 3, 4, 5, 6], [8, 9, 10]
        for bad in (
            None, tuple(s + h), s, s + h + [11], [False] + s[1:] + h,
            s + [8.0, 9, 10], s + [8, 9, []], s + [6, 8, 9], s + [8, 8, 9],
            s + [7, 8, 9], s + [8, 9, 18], s[::-1] + h, s + h[::-1],
            [8, 9, 10, 11, 12, 13, 0, 1, 3],
        ):
            with self.subTest(witness=bad), self.assertRaises(ValueError):
                evaluate(bad)


if __name__ == "__main__":
    unittest.main()
