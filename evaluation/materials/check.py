"""Replay every committed order and check both metrics. Optionally grade the JS submissions too."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import POLICIES, TASKS, task_root


def check(name, actual, expected):
    for key, value in expected.items():
        if key.startswith('ndcg_at_'):
            matches = math.isclose(actual[key], value, rel_tol=0., abs_tol=1e-12)
        else:
            matches = actual[key] == value
        if not matches:
            raise ValueError(f"{name} {key} differs from the original replay.")


def upstream(task, state, expected):
    logs = state / 'verifier'
    logs.mkdir()
    process = subprocess.run(
        [sys.executable, '-IBS', task/'tests/test_outputs.py'],
        env=dict(os.environ, ASB_VERIFY_LOCAL='1', ASB_VERIFY_STATE_DIR=str(state),
                 ASB_VERIFY_LOGS_DIR=str(logs)))
    result = json.loads((logs/'metrics.json').read_bytes())
    # An ordinary gate miss returns 1. A runner failure must never count as a miss.
    if 'error' in result or process.returncode != int(not result['passed']):
        raise ValueError(f"Verifier failed for {state.name}: {result}")
    check(state.name, result, {key: expected[key] for key in (*expected['gate_results'], 'gate_results', 'passed')})
    print(f"Upstream JS {state.name} {result['gate_results']}", flush=True)


def replay(repo, folder, deno):
    reference = json.loads((HERE/'results.json').read_bytes())
    if deno:
        version = subprocess.check_output(['deno', '--version'], text=True).splitlines()[0]
        if version.split()[:2] != ['deno', '2.9.4']:
            raise ValueError(f"Use Deno 2.9.4 for the original verifier. Found {version}")
    for name in TASKS:
        task = task_root(repo, name)
        for method in POLICIES:
            state = folder/f'{name}-{method}'
            command = [sys.executable, '-IBS']
            subprocess.run([*command, HERE/'run.py', repo, name, method, state], check=True)
            ledger = json.loads((state/'ledger.json').read_bytes())
            batches = [job['designs'] for job in ledger['jobs']]
            digest = sha256(json.dumps(batches, separators=(',', ':')).encode()).hexdigest()
            actual = json.loads(subprocess.check_output([*command, HERE/'score.py', repo, name, state]))
            expected = reference[name][method]
            check(state.name, dict(orders_sha256=digest, **actual), expected)
            print(f"Python {state.name} {actual}", flush=True)
            if deno:
                upstream(task, state, expected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path, help='Pinned Autonomous Science Bench checkout')
    parser.add_argument('--deno', action='store_true', help='Also run the upstream local verifier with Deno 2.9.4')
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        replay(args.repo.resolve(), Path(temp).resolve(), args.deno)
