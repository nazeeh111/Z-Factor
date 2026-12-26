"""Start with an empty lab, use the same commands as a researcher and inspect the saved work."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from integrations.demo import EXAMPLE, replay


ROOT = Path(__file__).resolve().parents[1]


class ResearchWorkflow(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.lab = Path(work.name)

    def call(self, *args, data=b''):
        reply = subprocess.run([sys.executable, '-IBS', ROOT/'research', *args],
                               input=data, capture_output=True, cwd=self.lab, timeout=180)
        self.assertEqual(reply.returncode, 0, reply.stderr)
        return reply.stdout

    def test_new_lab_first_batch_by_pipe_and_each_later_state(self):
        history = json.loads(self.call('--demo', '--json'))['history']
        self.assertEqual([r['measured'] for r in history], [6,10,14,18,22])
        self.assertEqual(history[1]['ids'], ['M094','M007','M053','M049'])
        self.assertEqual(history[1]['best_score'], 58.53)
        self.assertEqual(history[1]['picks'][3]['prediction_rank'], 31)
        for n in (0, 1, 2, 3, 4):
            table = self.call('--demo', '--table', str(n))
            rows = list(csv.DictReader(io.StringIO(table.decode())))
            self.assertEqual(len(rows), 103)
            self.assertEqual({row['id'] for row in rows if row['score']},
                             {k for record in history[:n+1] for k in record['ids']})
            plan = json.loads(self.call('--suggest', '-', '--batch', '4',
                                        '--remaining', str(16-4*n), data=table))
            self.assertEqual(plan['input_sha256'], sha256(table).hexdigest())
            self.assertEqual(plan['next'], history[n+1]['picks'] if n < 4 else [])
        self.assertEqual(list(self.lab.iterdir()), [])

    def test_never_access_unobserved_outcomes_during_first_choice(self):
        with (EXAMPLE/'measurements.csv').open() as stream:
            _, *rows = csv.reader(stream)
        designs = {i: list(map(float, x)) for i, *x, _ in rows}
        wanted = ['M094','M007','M053','M049']
        available = {k:float(y) for k,*_,y in rows if k in [*list(designs)[:6], *wanted]}
        # Any other label lookup would fail. Even changing all four results
        # cannot influence the proposals that requested them.
        _, before = replay(designs, available, 1)
        _, after = replay(designs, dict(available, **dict.fromkeys(wanted, -1)), 1)
        self.assertEqual(before[1]['ids'], wanted)
        self.assertEqual(before[1]['picks'], after[1]['picks'])
        self.assertNotEqual(before[1]['best_score'], after[1]['best_score'])

    def test_submit_a_real_witness_from_file_then_retry_on_stdin(self):
        example = ROOT/'examples/thermal'
        run = self.lab/'first run'
        request = self.call('--native', '--config', example/'project.json',
                            '--goal-file', example/'objective.txt', '--run', run)
        self.assertEqual(self.call('--resume', run), request)
        body = json.loads((example/'answer.json').read_bytes())
        body['request_id'] = json.loads(request)['request_id']
        file = self.lab/'answer.json'
        file.write_text(json.dumps(body))
        first = json.loads(self.call('--submit', run, file))
        saved = (run/'state.json').read_bytes()
        self.assertEqual((first['status'], first['completed']), ('verified', 1))
        again = json.loads(self.call('--submit', run, '-', data=file.read_bytes()))
        self.assertEqual(first, again)
        self.assertEqual(saved, (run/'state.json').read_bytes())

    def test_a_host_can_request_changes_and_reopen_the_full_packet(self):
        from integrations.continuation import expand
        run = self.lab/'spectrum'
        first = json.loads(self.call('--native', '--run', run, '--knowledge', 'isolated',
                                     'Recover the spectrum. ' * 120))
        response = dict(request_id=first['request_id'], strategy='Fourier transform',
                        claim='The spectrum may be flat.', certificate=[1],
                        research_check=dict(local_calculation='Use supplied samples.'))
        delta = json.loads(self.call('--submit', run, '--changes', data=json.dumps(response).encode()))
        self.assertEqual(delta['after'], first['request_id'])
        self.assertEqual(expand(first, delta), json.loads(self.call('--resume', run)))

    def test_interactive_data_are_the_actual_estimates_and_readings(self):
        page = self.call('--demo', '--html').decode()
        raw = page.split('<script type="application/json" id="data">')[1].split('</script>')[0]
        data = json.loads(raw)
        with (EXAMPLE/'measurements.csv').open() as stream:
            _, *rows = csv.reader(stream)
        truth = {k:float(y) for k,*_,y in rows}
        self.assertEqual(data['designs'], [row[:-1] for row in rows])
        for key, first_hit in [('budget', 1), ('fixed', 3), ('greedy', 4)]:
            run = data['runs'][key]
            self.assertEqual(len(run['readings']), 22)
            seen = set()
            for n, row in enumerate(run['history']):
                self.assertFalse(seen.intersection(row['ids']))
                seen.update(row['ids'])
                self.assertEqual(row['best_score'], max(truth[k] for k in seen))
                if n:
                    self.assertEqual(len(row['forecasts']), row['available'])
                    for pick in row['picks']:
                        self.assertAlmostEqual(pick['prediction'], row['forecasts'][pick['prediction_rank']-1])
            self.assertEqual(run['readings'], {k:truth[k] for k in seen})
            self.assertEqual(next(n for n,r in enumerate(run['history']) if 'M049' in r['ids']), first_hit)
