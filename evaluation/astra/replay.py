"""Recover the six paired outcomes from the captured bytes and clock receipts."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from grade import require, score

# Order in protocol.md. Native went first on the ruler, grid and area.
ORDER = ("ruler", "disks", "scope", "grid", "area", "sphere")
NATIVE_FIRST = {"ruler", "grid", "area"}
ARMS = ("native", "z")
TASKS = json.loads((HERE/'tasks.json').read_text())
TOL = Fraction(1, 10**8)


def submission(folder, problem, earliest):
    receipt = json.loads((folder/'receipt.json').read_text())
    start, length = receipt['start_utc_unix'], receipt['closed_seconds']
    require(start >= earliest and 0 <= length <= receipt['seconds'] == 300, 'Window or order')
    require(receipt['captured_at'] + .01 >= start + length, 'Inconsistent closing time')
    measured = receipt['files']
    require({p.name for p in folder.iterdir()} == {'receipt.json', *measured}, 'Missing or extra artifact')
    for name in measured:
        require(name in {'certificate.json', 'events.jsonl', 'report.md'}, 'Unknown file')
        meta = measured[name]
        require(0 <= meta['seconds'] <= length+.0001, 'Outside window')
        require(sha256((folder/name).read_bytes()).hexdigest() == meta['sha256'], 'File mismatch')
    captured = receipt['captured_at'] - start
    if 'certificate.json' not in measured:
        return length, None, 'absent', start+length, captured
    try:
        value = score(problem, (folder/'certificate.json').read_bytes())
    except (ValueError, TypeError, ArithmeticError) as e:
        return length, None, 'rejected: '+str(e), start+length, captured
    return length, value, 'feasible', start+length, captured


def compare(problem, a, b):
    if a is None or b is None:
        return 'tie' if a == b else ('native' if b is None else 'z')
    delta = (b-a) * (1 if TASKS[problem]['direction'] == 'max' else -1)
    if abs(delta) <= (TOL if problem in {'disks', 'area'} else 0):
        return 'tie'
    return 'z' if delta > 0 else 'native'


def results():
    rows = []
    totals = {arm: dict(seconds=0, captured=0, feasible=0, improvements=0) for arm in ARMS}
    end = 0
    for index, task in enumerate(ORDER):
        pair = dict(task=task, suite=TASKS[task]['suite'])
        for i, arm in enumerate(ARMS if task in NATIVE_FIRST else reversed(ARMS)):
            folder = HERE/'results'/f'{2*index+i+1:02d}'
            elapsed, value, status, end, captured = submission(folder, task, end)
            pair[arm] = dict(value=value, status=status, seconds=elapsed, slot=folder.name)
            total = totals[arm]
            total['seconds'] += elapsed
            total['captured'] += captured
            if value is not None:
                total['feasible'] += 1
                ref = Fraction(TASKS[task]['reference'])
                total['improvements'] += (value > ref if TASKS[task]['direction'] == 'max' else value < ref)
        pair['winner'] = compare(task, pair['native']['value'], pair['z']['value'])
        rows.append(pair)
    return rows, totals


def display(value):
    if value is None:
        return '—'
    return str(value) if type(value) is int else f'{float(value):.10f}'


if __name__ == '__main__':
    rows, totals = results()
    for pair in rows:
        print(pair['task'], *(display(pair[a]['value']) for a in ARMS), pair['winner'])
        for a in ARMS:
            if pair[a]['status'] != 'feasible':
                print(' ', a, pair[a]['status'])
    for suite in ('HorizonMath', 'AlphaEvolve', 'Overall'):
        winners = [r['winner'] for r in rows if suite == 'Overall' or r['suite'] == suite]
        print(suite, {k: winners.count(k) for k in ('native', 'z', 'tie')})
    for a, t in totals.items():
        print(f"{a}  {t['feasible']}/{len(rows)} feasible, {t['improvements']} strict reference "
              f"improvements, {t['seconds']:.2f} seconds charged")
        if t['feasible']:
            print(f"  Seconds per feasible submission: {t['seconds']/t['feasible']:.2f} charged, "
                  f"{t['captured']/t['feasible']:.2f} through capture")
