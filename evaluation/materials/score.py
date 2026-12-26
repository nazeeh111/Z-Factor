"""Verify orders and compute the ASB numerical gates independently of the planner."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import runpy
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import TASKS, task_root


def score(repo, name, state):
    tests = task_root(repo, name)/'tests'
    sys.path.insert(0, str(tests))
    v = runpy.run_path(str(tests/'test_outputs.py'))
    from asb_verify.report import evaluate_gates
    expected = json.loads((tests/'data/expected.json').read_bytes())
    log = json.loads((state/'ledger.json').read_bytes())
    model = (state/'deliverables/final_model.js').read_bytes()
    if log['deliverables'][-1]['sha256'] != sha256(model).hexdigest():
        raise ValueError('Changed JavaScript model.')
    scores = json.loads((state/'scores.json').read_bytes())
    designs, truth, *_ = v['evaluation_set'](expected)
    if set(designs) != scores.keys() or not all(math.isfinite(y) for y in scores.values()):
        raise ValueError("Missing, invalid or extra evaluation score.")
    pred = [scores[k] for k in designs]
    threshold = v.get('RELEVANCE_THRESHOLD', 0.)
    k = v['TOP_K']
    ndcg = v['ranking_metrics'](pred, truth, threshold, k=k)['ndcg']
    # Recompute the discounted gain independently using a stable pair sort.
    relevant = [max(0., y-threshold) for y in truth]
    def gain(values):
        return math.fsum(x/math.log2(i+2) for i,x in enumerate(values[:k]))
    ordered = sorted(zip(pred, relevant), key=lambda pair: -pair[0])
    ratio = gain([x for _,x in ordered])/gain(sorted(relevant, reverse=True))
    if abs(ndcg-ratio) > 1e-12:
        raise ValueError("Different ranking result.")
    actual = expected['query_truth']
    if name == 'oxide':
        actual = {k: {v['MEASUREMENT']: value} for k,value in actual.items()}
    queried = v['check_ledger'](log, campaign_id=v['CAMPAIGN_ID'], backend='replay',
                                stage_pools=[expected['pool']]*4, batch_sizes=v['BATCH_SIZES'],
                                truth=actual, id_field='sample_id', measurements=expected['measurements'])
    if name == 'alloy':
        counts = [len(set(queried) & peak) for peak in v['derive_peaks'](expected)]
        discovery = v['discovery_score'](counts)
        direct = min(counts)/20+sum(counts)/40
        key = 'discovery_score'
    else:
        standouts = v['derive_standouts'](expected)
        discovery = v['capped_standouts'](set(queried) & standouts, expected)
        assignments = dict(zip(expected['pool'],expected['pool_libraries'],strict=True))
        counts = [sum(k in standouts and assignments[k]==lib for k in queried)
                  for lib in sorted(set(assignments.values()))]
        direct = sum(min(28,count) for count in counts)
        key = 'standout_catalysts'
    if abs(discovery-direct)>1e-12:
        raise ValueError("Different discovery result.")
    metrics = evaluate_gates({key: discovery, f'ndcg_at_{k}': ndcg}, v['GATES'])
    return dict(orders=len(queried), counts=counts, **metrics)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path)
    parser.add_argument('task', choices=TASKS)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(score(args.repo.resolve(), args.task, args.output.resolve()), indent=2))
