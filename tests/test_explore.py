import json
from pathlib import Path
import tempfile
import unittest

from zfactor import explore


class ExploreTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'search.json'
        self.data = self.path.with_name('readings.txt')
        self.data.write_text('1')
        self.saved = dict(checkpoint=self.path, inputs=[self.data], scope='gain at 20 degrees')

    def test_a_weaker_mechanism_can_unlock_the_best(self):
        # Two symmetric routes score 7. Only the weaker route B permits the combined design.
        def move(parent, donor, rng):
            if parent == 'A':
                return 'A2' if donor == 'B' else 'B'
            return 'AB' if donor == 'A' else 'A'
        scores = {'A': 7, 'A2': 7, 'B': 4, 'AB': 11}
        result = explore('A', move, scores.get, trials=8, key=lambda x: x[0])
        self.assertEqual((result.best, result.score), ('AB', 11))
        self.assertEqual(len(result.leaders), 2)
        self.assertEqual(explore('A', move, scores.get, trials=8, width=1).best, 'A')

    def test_keep_first_tie_and_treat_infeasibility_separately(self):
        answers = iter([[2], [3], [4], None])
        def score(x):
            return {1: 0, 2: 0, 3: None, 4: -1}[x[0]]
        def propose(x, other, rng):
            x[0] = -1
            other[0] = -1
            return next(answers)
        result = explore([1], propose, score, trials=4)
        self.assertEqual(result.best, [1])
        self.assertEqual((result.trials, result.last_gain), (4, 0))
        self.assertEqual(result.leaders, [[1], [4]])

    def test_resume_with_total_budget_and_deterministic_replay(self):
        def move(a, b, rng):
            return a + b + rng.randint(-3, 6)
        def run(trials, step=move, **options):
            return explore(1, step, lambda x: -abs(x-500), trials=trials,
                           seed=42, width=5, **options)
        direct = run(50)
        calls = []
        def interrupted(*args):
            if len(calls) == 13:
                raise RuntimeError('interrupted')
            calls.append(1)
            return move(*args)
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            run(50, interrupted, **self.saved)
        self.assertEqual(run(13, **self.saved).trials, 13)
        again = run(50, lambda *args: calls.append(1) or move(*args), **self.saved)
        self.assertEqual(len(calls), 50)
        self.assertEqual(again, direct)
        self.assertEqual(run(50, lambda *_: self.fail('repeated'), **self.saved), direct)
        self.assertLessEqual(len(again.leaders), 5)
        with self.assertRaises(ValueError):
            run(49, **self.saved)

    def test_numerical_ties_do_not_evict_a_different_score(self):
        for a, b in [(1, 1.0), (0.0, -0.0), (2**56, float(2**56))]:
            with self.subTest(a=a):
                children = iter([b, -1])
                run = explore(a, lambda *_: next(children), lambda x: x, trials=2, width=2)
                self.assertEqual(run.leaders, [a, -1])
                self.assertIs(type(run.best), type(a))

    def test_resume_preserves_iteration_order_inside_a_witness(self):
        def step(x, other, rng):
            x[next(iter(x))] += 1
            return x
        def experiment(n, **kw):
            return explore({"z": 0, "a": 0}, step, lambda x: sum(x.values()),
                           trials=n, **kw)
        experiment(1, **self.saved)
        actual = experiment(2, **self.saved)
        self.assertEqual(actual.best, {"z": 2, "a": 0})
        self.assertEqual(actual, experiment(2))

    def test_reused_solver_buffer_and_backup_are_independent(self):
        buffer = [0]
        def step(x, y, rng):
            buffer[0] += 1
            return buffer
        result = explore([0], step, lambda a: -(a[0] - 3)**2, trials=5)
        self.assertEqual(result.best, [3])
        self.assertEqual(result.leaders, [[3], [2], [1], [0]])

    def test_recheck_all_leaders_and_scope_before_spending(self):
        def run(score=lambda x: x, **kw):
            return explore(1, lambda x, y, rng: x + 1, score, trials=3,
                           **{**self.saved, **kw})
        run()
        content = self.path.read_bytes()
        for change in ({'scope': 'gain at 21 degrees'}, {'score': lambda x: x if x != 1 else 0},
                       {'seed': 1}, {'key': str}, {'inputs': []}):
            with self.assertRaises(ValueError):
                run(**change)
        self.data.write_text('2')
        with self.assertRaises(ValueError):
            run()
        self.assertEqual(content, self.path.read_bytes())

    def test_changed_data_during_step_does_not_publish_a_new_best(self):
        def step(*_):
            self.data.write_text('changed')
            return 2
        with self.assertRaises(ValueError):
            explore(1, step, float, trials=1, **self.saved)
        self.data.write_text('1')
        first = explore(1, step, float, trials=0, **self.saved)
        self.assertEqual(first.best, 1)

    def test_reject_bad_scores_and_foreign_files(self):
        self.path.write_text('{"note": "lab data"}')
        with self.assertRaises(ValueError):
            explore(0, None, int, trials=0, **self.saved)
        self.assertEqual(json.loads(self.path.read_text()), {'note': 'lab data'})
        for score in (None, False, float('nan'), float('inf'), '5'):
            with self.assertRaises(ValueError):
                explore(1, None, lambda _: score, trials=0)
        for options in ({'trials': -1}, {'trials': True}, {'width': 0},
                        {'checkpoint': self.path}, {'seed': False}):
            with self.assertRaises(ValueError):
                explore(1, None, int, **{'trials': 0, **options})
