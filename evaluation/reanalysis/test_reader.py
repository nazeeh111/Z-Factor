"""Unsealed examples and cross-checks. Run python3 -B test_reader.py."""

import unittest
from itertools import combinations, permutations
from math import prod

from reader import _flow, _max_flow, _optics, _repair_index, _trees, solve


def example(family, costs=None):
    """Deterministic public rows with IDs out of order and threshold cases."""
    ids = [i for i in range(18) if i not in (2, 7, 15, 16)]
    if costs is None:
        costs = [4 if i in ids[:8] else 7 for i in range(18)]
    if family == "trees":
        edges = [(i, j) for i, j in combinations(range(8), 2) if j > i + 1]
        payloads = [list(edges[(4 + i * 8) % len(edges)]) for i in range(18)]
    elif family == "flow":
        fixed = {(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (1, 4), (2, 5)}
        arcs = sorted(set(permutations(range(6), 2)) - fixed)
        payloads = [
            [*arcs[(10 + i * 7) % len(arcs)], 1 + (11 * i + 3) % 12] for i in range(18)
        ]
    else:
        payloads = [
            [(7 * i + 5) % 31 - 15, 15 - (i * i + 2) % 31, (13 * i) % 31 - 15]
            for i in range(18)
        ]
    return [
        {
            "id": i,
            "cost": costs[i],
            "readings": [120, 0, 100 if i in ids else 99, 101, 90],
            "data": payloads[i],
        }
        for i in reversed(range(18))
    ]


def _connected(seven):
    seen = {0}
    previous = 0
    while previous != len(seen):
        previous = len(seen)
        for u, v in seven:
            if u in seen:
                seen.add(v)
            if v in seen:
                seen.add(u)
    return len(seen) == 8


def _direct_value(family, points):
    if family == "trees":
        edges = [(i, i + 1) for i in range(7)] + points
        return sum(_connected(t) for t in combinations(edges, 7))
    if family == "optics":
        columns = list(zip(*[(1, *p) for p in points]))
        gram = [[sum(x * y for x, y in zip(a, b)) for b in columns] for a in columns]
        total = 0
        for order in permutations(range(4)):
            swaps = sum(a > b for a, b in combinations(order, 2))
            total += (-1) ** swaps * prod(gram[i][j] for i, j in enumerate(order))
        return total

    arcs = [(i, i + 1, 2) for i in range(5)] + [(1, 4, 1), (2, 5, 1)] + points

    def min_cut(s, t):
        return min(
            sum(c for u, v, c in arcs if (bits >> u) & 1 and not (bits >> v) & 1)
            for bits in range(64)
            if (bits >> s) & 1 and not (bits >> t) & 1
        )

    return min_cut(0, 5) + min_cut(1, 4)


def _exhaustive(family, rows):
    """Use explicit pairs from outside each design and a separate f calculation."""
    items = {row["id"]: row for row in rows}
    ids = sorted(
        i for i, r in items.items() if sum(x >= 100 for x in r["readings"]) >= 3
    )
    scores = {
        frozenset(s): _direct_value(family, [items[i]["data"] for i in s])
        for s in combinations(ids, 6)
        if sum(items[i]["cost"] for i in s) <= 29
    }
    nominal = max(scores.values())
    first = min(sorted(s) for s, v in scores.items() if v == nominal)
    candidates = []
    for s, value in scores.items():
        outside = set(ids) - s
        losses = []
        for lost in combinations(sorted(s), 2):
            kept = s.difference(lost)
            losses.append(
                max(scores.get(kept.union(p), 0) for p in combinations(outside, 2))
            )
        candidates.append((min(value, *losses), sorted(s), losses))
    best = max(v for v, _, _ in candidates)
    winners = [(s, trace) for v, s, trace in candidates if v == best]
    witness, trace = min(winners)
    return {
        "eligible": ids,
        "nominal": nominal,
        "retained": True,
        "best": best,
        "witness": witness,
        "ties": len(winners),
        "payoffs": trace,
    }, first


class ReaderTests(unittest.TestCase):
    def test_complete_answers(self):
        for family in ("trees", "optics", "flow"):
            with self.subTest(family=family):
                rows = example(family)
                expected, first = _exhaustive(family, rows)
                self.assertEqual(solve(family, rows, first), (expected, first))
                self.assertGreater(expected["best"], 0)

    def test_tied_zero_nominal_and_lost_eligibility(self):
        rows = example("optics", [2] * 18)
        for row in rows:
            row["data"] = [0, 0, 0]
        old = [0, 1, 3, 4, 5, 8]
        answer, first = solve("optics", rows, old)
        self.assertEqual(first, [0, 1, 3, 4, 5, 6])
        self.assertEqual(answer["witness"], first)
        self.assertEqual(answer["ties"], 3003)
        self.assertEqual(answer["nominal"], 0)
        self.assertEqual(answer["best"], 0)
        self.assertEqual(answer["payoffs"], [0] * 15)
        self.assertIs(answer["retained"], True)
        for row in rows:
            if row["id"] in (2, 8):
                row["readings"][2] = 199 - row["readings"][2]
        self.assertIs(solve("optics", rows, old)[0]["retained"], False)

    def test_boundary_budget_no_repair_and_empty(self):
        rows = example("trees", [4, 5, 7, 5, 5, 5, 5] + [7] * 11)
        answer, first = solve("trees", rows, [])
        self.assertIs(answer["retained"], False)
        self.assertEqual(first, [0, 1, 3, 4, 5, 6])
        self.assertEqual(answer["ties"], 1)
        self.assertGreater(answer["nominal"], 0)
        self.assertEqual(answer["best"], 0)
        self.assertEqual(answer["payoffs"], [0] * 15)
        with self.assertRaisesRegex(ValueError, "no feasible"):
            solve("trees", example("trees", [5] * 18), [])

    def test_loss_order_and_excluding_both_losses(self):
        scores = {
            tuple(i for i in range(8) if i not in (u, v)): 10 * u + v
            for u, v in combinations(range(8), 2)
        }
        top, payoffs = _repair_index(scores)
        self.assertEqual(top, tuple(range(6)))
        self.assertEqual(
            payoffs(top),
            [1, 2, 3, 4, 5, 12, 13, 14, 15, 23, 24, 25, 34, 35, 45],
        )

    def test_no_loss_limits_guarantee(self):
        rows = example("optics", [2] * 18)
        answer, _ = solve("optics", rows, [])
        points = [r["data"] for r in rows if r["id"] in answer["witness"]]
        self.assertEqual(answer["best"], _direct_value("optics", points))
        self.assertLess(answer["best"], min(answer["payoffs"]))

    def test_path_and_cycle(self):
        value = _trees({0: (0, 7)})
        self.assertEqual(value(()), 1)
        self.assertEqual(value((0,)), 8)

    def test_intercept_and_large_integer(self):
        points = [(15, 15, 15), (15, -15, -15), (-15, 15, -15), (-15, -15, 15)]
        self.assertEqual(_optics(points + points[:2])(range(6)), 11_664_000_000)

    def test_reverse_residual_and_fresh_capacities(self):
        capacity = [[0] * 6 for _ in range(6)]
        # First shortest path 0-1-3-5 must be rerouted to admit a second unit.
        for u, v in ((0, 1), (0, 2), (1, 3), (1, 4), (2, 3), (3, 5), (4, 5)):
            capacity[u][v] = 1
        self.assertEqual(_max_flow(capacity, 0, 5), 2)
        self.assertEqual(_max_flow(capacity, 0, 5), 2)
        self.assertEqual(_flow({})(()), 5)


if __name__ == "__main__":
    unittest.main()
