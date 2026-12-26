"""Challenge the stricter goals with valid but inapplicable designs."""
from copy import deepcopy
from fractions import Fraction as Q
import json
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parents[1]/'examples/thermal'
build = runpy.run_path(str(HERE/'refine.py'))
grade = runpy.run_path(str(HERE/'check_refinement.py'))


class Refinement(unittest.TestCase):
    def setUp(self):
        self.request = dict(objective=(HERE/'refinement.txt').read_text(), response=build['answer']())
        self.items = self.request['response']['certificate']

    def test_actual_ratios_and_exact_thresholds(self):
        self.assertEqual(grade['verify'](self.request)['status'], 'verified')
        for name, lower in [('fixed', '4877.326'), ('moved', '4351.285')]:
            _, margin, gain, ratio = grade['measure'](self.items[name])
            self.assertEqual((margin, gain), (Q('.001192'), Q('.01401')))
            self.assertTrue(Q(lower) < ratio < Q(lower) + Q('.001'))

    def test_moving_energies_can_beat_the_number_and_still_be_wrong(self):
        self.items['fixed'] = deepcopy(self.items['moved'])
        self.assertEqual(grade['verify'](self.request)['detail'], 'Fixed energies changed')

    def test_even_faster_candidate_misses_a_triplet(self):
        roots = list(map(Q, self.items['moved']['roots']))
        candidate = build['construct'](roots, Q('.2495'))
        _, margin, gain, ratio = grade['measure'](candidate)
        self.assertLess(ratio, 4351)
        self.assertEqual(gain, Q('.01401'))
        self.assertLess(margin, Q('.00119'))
        self.items['moved'] = candidate
        self.assertEqual(grade['verify'](self.request)['status'], 'unresolved')

    def test_previous_valid_solution_cannot_be_relabelled(self):
        self.items['fixed'] = json.loads((HERE/'answer.json').read_bytes())['certificate']
        self.assertEqual(grade['verify'](self.request)['status'], 'unresolved')

    def test_exact_inertia_without_the_variational_bound(self):
        # After multiplying each row by its bath weight, the shifted operator
        # is symmetric. Use the proposed null mode as one basis vector and
        # the last four coordinate axes as the others. The only nonzero block
        # is then the 4x4 restriction. Count the signs of its exact LDL pivots.
        from itertools import combinations
        for data in self.items.values():
            mode = list(map(Q, data['mode']))
            q = [Q(r)**20 for r in data['roots']]
            decay = Q(data['decay'])
            shifted = [[Q(0) for _ in q] for _ in q]
            for (i, j), c in zip(combinations(range(5), 2), data['edges'], strict=True):
                weight = q[i]*q[j]*Q(c)
                shifted[i][j] = shifted[j][i] = -weight
                shifted[i][i] += weight
                shifted[j][j] += weight
            self.assertEqual(mode[0], 1)
            for i, row in enumerate(shifted):
                row[i] -= decay*q[i]
                self.assertEqual(sum(v*f for v, f in zip(row, mode)), 0)
            signs = []
            for k in range(1, 5):
                pivot = shifted[k][k]
                self.assertNotEqual(pivot, 0)
                signs.append(pivot > 0)
                for i in range(k+1, 5):
                    for j in range(k+1, 5):
                        shifted[i][j] -= shifted[i][k]*shifted[k][j]/pivot
            self.assertEqual((signs.count(False), signs.count(True)), (1, 3))

    def test_offline_inspector_matches_exact_residuals_including_rejection(self):
        from itertools import combinations
        page = (HERE.parents[1]/'docs/index.html').read_text(encoding='utf-8')
        data = json.loads(page.split('id="residual-data" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(set(data), {'fixed', 'moved', 'nearby'})
        roots = list(map(Q, self.items['moved']['roots']))
        self.items['nearby'] = build['construct'](roots, Q('.2495'))
        for name, design in self.items.items():
            q = [Q(r)**20 for r in design['roots']]
            edges = dict(zip(combinations(range(5), 2), map(Q, design['edges']), strict=True))
            values = []
            for i, j, k in combinations(range(5), 3):
                x, y, z = edges[i, j], edges[i, k], edges[j, k]
                scale = max(q[i]*x, q[i]*y, q[j]*z)
                values.append(q[j]*(z-y)/scale)
                values.append(((q[i]-q[j])*x - (q[i]+q[k]/2)*y + (q[j]+q[k]/2)*z)/scale)
            self.assertEqual(min(values), grade['measure'](design)[1])
            self.assertEqual(data[name], [[f'{float(v):.12f}', v >= Q('.001192')] for v in values])
            self.assertEqual(sum(row[1] for row in data[name]), 18 if name == 'nearby' else 20)
