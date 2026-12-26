"""Active experiment design through the single file and the full project CLI."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from zfactor import Surface, suggest


ROOT = Path(__file__).resolve().parents[1]


class BatchTest(unittest.TestCase):
    def setUp(self):
        self.x = {k: [k/10] for k in range(11)}
        self.y = {0: 10., 10: 20.}

    def test_two_observations_against_explicit_inverse(self):
        plan = suggest(self.x, self.y, batch=9)
        self.assertEqual(set(plan.ids), set(range(1, 10)))
        c = math.sqrt(6)/.32
        def k(d):
            return (1+c*d)*math.exp(-c*d)
        for row in plan.picks:
            x = row['id']/10
            expected = 15+5*(k(1-x)-k(x))/(1.03-k(1))
            self.assertAlmostEqual(plan.predict([x]), expected, places=11)
            self.assertAlmostEqual(row['prediction'], expected, places=11)
        p = plan.picks[0]
        a, b = k(p['id']/10), k(1-p['id']/10)
        reduction = (1.03*(a*a+b*b)-2*k(1)*a*b)/(1.03**2-k(1)**2)
        self.assertAlmostEqual(p['novelty']**2, 1-reduction, places=11)

    def test_resume_partway_through_a_batch_does_not_invent_data(self):
        whole = suggest(self.x, self.y, batch=8)
        later = suggest(self.x, self.y, batch=5, pending=iter(whole.ids[:3]))
        self.assertEqual(whole.ids[3:], later.ids)
        self.assertEqual(whole.predict, later.predict)
        for first, second in zip(whole.picks[3:], later.picks):
            self.assertAlmostEqual(first['novelty'], second['novelty'])
        rebuilt = Surface(**json.loads(json.dumps(asdict(later.predict))))
        self.assertEqual(rebuilt([.4]), whole.predict([.4]))

    def test_cold_start_flat_and_duplicate_coordinates(self):
        space = {'a':[0], 'b':[1], 'c':[2], 'd':[0], 'e':[0]}
        cold = suggest(space, {}, batch=8)
        self.assertEqual(cold.ids, ['b', 'a', 'c'])
        self.assertIsNone(cold.predict([2]))
        self.assertTrue(all(p['prediction'] is None for p in cold.picks))
        flat = suggest(space, {'b': 4, 'd': 4}, batch=9)
        self.assertEqual(flat.ids, ['c'])
        self.assertEqual(flat.predict([2]), 4)
        self.assertEqual(suggest(space, {'d': 1}, pending=['b', 'c']).ids, [])
        self.assertEqual(suggest({'a':[2], 'b':[2]}, {}, batch=2).ids, ['a'])

    def test_earlier_picks_discount_neighbours_even_when_labels_tie(self):
        space = {'a':[0], 'b':[1], 'c':[.99], 'd':[.5]}
        self.assertEqual(suggest(space, {'a': 3}, batch=2).ids, ['b','d'])
        self.assertEqual(suggest(space, {'a': 3}, pending=['b']).ids, ['d'])

    def test_direction_rescaling_and_correction(self):
        greedy = dict(batch=1, exploration=0)
        self.assertEqual(suggest(self.x, self.y, **greedy).ids, [9])
        self.assertEqual(suggest(self.x, self.y, minimize=True, **greedy).ids, [1])
        x = {k:[k*200-12, 4] for k in self.x}
        copy = deepcopy(x)
        original = suggest(x, {10:3, 0:1}, batch=5)
        self.assertEqual(original.ids, suggest(self.x, self.y, batch=5).ids)
        self.assertEqual(suggest(x, {10:-1, 0:1}, **greedy).ids, [1])
        self.assertEqual(x, copy)
        self.assertEqual(suggest(self.x, self.y, batch=0).ids, [])

    def test_bad_scores_features_and_invalid_reservations(self):
        for bad in (None, math.inf, math.nan, True, '4', 10**500):
            with self.assertRaises(ValueError):
                suggest(self.x, {0:bad})
            with self.assertRaises(ValueError):
                suggest({0:[bad]}, {})
        for x,y in (({},{}), ({1:[]},{}), ({0:[1],1:[2,3]},{}), (self.x, {42:0})):
            with self.assertRaises(ValueError):
                suggest(x,y)
        for kw in (dict(pending=[10]), dict(pending=[11]), dict(pending=[2,2]),
                   dict(batch=True), dict(batch=-1), dict(minimize=0), dict(exploration=-1)):
            with self.assertRaises(ValueError):
                suggest(self.x, self.y, **kw)
        for row in ([],[1,2],[math.inf]):
            with self.assertRaises(ValueError):
                suggest(self.x, self.y).predict(row)
        with self.assertRaises(ValueError):
            suggest({'a':[1]}, {'a':1}).predict([2])

    def test_real_cli_matches_standalone_and_never_edits_the_table(self):
        with TemporaryDirectory() as directory:
            p = Path(directory)
            tool = shutil.copy2(ROOT/'zfactor.py', p)
            data = b'id,setting,score\r\nA,0,1\r\nB,1,\r\nC,2,pending\r\nD,3,4\r\n'
            table = p/'input table.csv'
            table.write_bytes(data)
            def command(script, option):
                return subprocess.run([sys.executable, '-IBS', script, option, table, '--batch', '2',
                                       '--minimize'], cwd=p, capture_output=True, text=True, timeout=120)
            a = command(tool, 'suggest')
            b = command(ROOT/'research', '--suggest')
            self.assertEqual((a.returncode,b.returncode),(0,0),a.stderr+b.stderr)
            self.assertEqual(a.stdout, b.stdout)
            output = json.loads(a.stdout)
            self.assertEqual(output['best']['id'], 'A')
            self.assertEqual([v['id'] for v in output['next']], ['B'])
            self.assertEqual(output['input_sha256'], sha256(data).hexdigest())
            self.assertEqual(table.read_bytes(), data)
            self.assertEqual(set(p.iterdir()), {Path(tool), table})
            table.write_bytes(data+b'B,4,\r\n')
            bad = command(tool,'suggest')
            self.assertEqual((bad.returncode,bad.stdout),(2,''))
            self.assertIn('unique id',bad.stderr)

    def test_budget_caps_new_tests_and_controls_exploration(self):
        for count, expected in [(30, 2.4), (16, 2.4), (12, 1.6), (5, .8), (4, 0), (2, 0), (0, 0)]:
            plan = suggest(self.x, self.y, pending=[2], batch=4, remaining=count)
            self.assertEqual(plan.exploration, expected)
            self.assertEqual(plan.available, 8)
            self.assertEqual(len(plan.ids), min(4, count))
            self.assertNotIn(2, plan.ids)
        override = suggest(self.x, self.y, batch=6, remaining=2, exploration=2.4)
        self.assertEqual(override.ids, suggest(self.x, self.y, batch=2, exploration=2.4).ids)
        self.assertEqual(suggest(self.x, self.y).exploration, 1.6)
        for bad in (-1, .5, True):
            with self.assertRaises(ValueError):
                suggest(self.x, self.y, remaining=bad)

    def test_rank_is_by_prediction_alone_and_excludes_reserved_locations(self):
        for minimize in [True, False]:
            plan = suggest(self.x, self.y, minimize=minimize, pending=[8], batch=8)
            order = sorted(plan.ids, key=lambda k: plan.predict(self.x[k]), reverse=not minimize)
            self.assertEqual([item['prediction_rank'] for item in plan.picks],
                             [order.index(k)+1 for k in plan.ids])
        self.assertIsNone(suggest(self.x, {}).picks[0]['prediction_rank'])
        self.assertIsNone(suggest(self.x, {1:5}).picks[0]['prediction_rank'])
        tied = suggest({0:[-1], 1:[1], 2:[0], 3:[0]}, {0:4, 1:6}, batch=5)
        self.assertEqual(tied.available, 1)
        self.assertEqual(tied.ids, [2])

    def test_pipeline_csv_identifiers_and_actionable_errors(self):
        command = [sys.executable, '-IBS', ROOT/'research', '--suggest', '-', '--ids']
        def pipe(data):
            return subprocess.run(command, input=data, capture_output=True, timeout=120)
        result = pipe('\ufeffid,x,score\n"α,β",1,\n'.encode())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode(), 'id\n"α,β"\n')
        bad = pipe(b'id,x,score\nA,1,2\nB,private,3\n')
        self.assertEqual((bad.returncode, bad.stdout), (2, b''))
        self.assertIn(b'line 3, column 2', bad.stderr)
        self.assertNotIn(b'private', bad.stderr)

    def test_sample_ids_are_never_silently_rewritten(self):
        for option in ([], ['--ids']):
            def call(identifier):
                return subprocess.run(
                    [sys.executable, '-IBS', ROOT/'zfactor.py', 'suggest', '-', *option],
                    input='id,x,score\n"'+identifier+'",1,\n', capture_output=True, text=True, timeout=120)
            for identifier in (' A ', 'A\rB'):
                bad = call(identifier)
                self.assertEqual((bad.returncode, bad.stdout), (2, ''))
                self.assertIn('control characters from the id at line', bad.stderr)
            for identifier in ('A', 'A B'):
                ok = call(identifier)
                self.assertEqual(ok.returncode, 0, ok.stderr)
                self.assertEqual(ok.stdout.splitlines()[1] if option else json.loads(ok.stdout)['next'][0]['id'],
                                 identifier)
