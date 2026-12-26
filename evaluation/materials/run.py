"""Run a frozen acquisition policy with the actual Autonomous Science Bench replay lab."""
import argparse
import csv
from dataclasses import asdict
import json
import math
from pathlib import Path
from statistics import fmean, pstdev
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from zfactor import suggest

PIN = "357dbed4e81d959f9c2d415042ef910d5f1c78e4"
TASKS = {"alloy": "kusne-lab/coercivity-peak-search", "oxide": "gregoire-lab/oer-composition-screen"}
POLICIES = ("coverage", "greedy", "default", "tapered")


def task_root(repo, name):
    for args, expected in [(('rev-parse','HEAD'), PIN), (('status','--porcelain'), '')]:
        if subprocess.check_output(['git','-C',repo,*args], text=True).strip() != expected:
            raise ValueError(f"Use a clean checkout at {PIN}.")
    return repo/'tasks/materials'/TASKS[name]


def read_data(task, alloy):
    folder = task/'environment/data'
    def read(pattern):
        with next(folder.glob(pattern)).open(newline='') as stream:
            return list(csv.DictReader(stream))
    seeds, candidates, reserved = (read(p) for p in ('*measurements.csv','candidate*.csv','evaluation*.csv'))
    target = 'coercivity_mt' if alloy else 'overpotential_v'
    groups, labels, tests = {}, {}, {}
    for rows, destination in [(seeds, groups), (candidates, groups), (reserved, tests)]:
        for row in rows:
            group = row.get('library','alloy')
            columns = ['co_at_pct','fe_at_pct','ni_at_pct'] if alloy else group.split('-')
            key = row['sample_id'] if rows is not reserved else row['design']
            destination.setdefault(group, {})[key] = [float(row[c]) for c in columns]
            if rows is seeds:
                labels[key] = float(row[target])
    return groups, labels, tests, target


def choose(space, readings, count, minimize, policy, stage):
    if policy != "coverage":
        return suggest(space, readings, batch=count, minimize=minimize,
                       remaining=(4-stage)*count if policy == "tapered" else None,
                       exploration=0 if policy == "greedy" else None).ids
    floor = {k: min(math.dist(x, space[j]) for j in readings) for k,x in space.items() if k not in readings}
    picks = []
    for _ in range(count):
        new = max(floor, key=lambda k: round(floor[k], 12))
        picks.append(new)
        del floor[new]
        for k in floor:
            floor[k] = min(floor[k], math.dist(space[new], space[k]))
    return picks


def fit(groups, labels, tests, alloy):
    models, predictions = {}, {}
    for group, space in groups.items():
        readings = {k:labels[k] for k in space if k in labels}
        model = suggest(space, readings, batch=0).predict
        raw = {k:model(x) for k,x in tests[group].items()}
        offset = 0 if alloy else fmean(raw.values())
        divisor = 1 if alloy else -(pstdev(raw.values()) or 1.)
        predictions.update({k:(p-offset)/divisor for k,p in raw.items()})
        models[group] = dict(asdict(model), offset=offset, divisor=divisor)
    return models, predictions


def campaign(repo, name, policy, out):
    task = task_root(repo, name)
    sys.path.insert(0, str(repo/'runtime'))
    from asb_lab.server import Lab
    alloy = name == "alloy"
    groups, labels, tests, target = read_data(task, alloy)
    out.mkdir(parents=True, exist_ok=False)
    lab = Lab(task/'environment/lab/campaign/campaign.json', out)
    size = 16 if alloy else 12
    for stage in range(4):
        picks = []
        for space in groups.values():
            readings = {k:labels[k] for k in space if k in labels}
            picks.extend(choose(space, readings, size, not alloy, policy, stage))
        job = lab.submit_experiment(dict(designs=picks))['job']
        data = {row['sample_id']: row[target] for row in job['results']}
        if set(data) != set(picks) or labels.keys() & data.keys():
            raise ValueError("Unexpected lab response.")
        labels.update(data)
        print(name, policy, stage+1, lab.spent(), flush=True)
    models, predictions = fit(groups, labels, tests, alloy)
    source = 'const models = '+json.dumps(models, separators=(',', ':'), allow_nan=False)+';\n'
    source += (HERE/'predict.js').read_text()
    lab.submit_deliverable(dict(kind='js-predictor', format_version=1, source=source))
    (out/'scores.json').write_text(json.dumps(predictions, allow_nan=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path)
    parser.add_argument('task', choices=TASKS)
    parser.add_argument('policy', choices=POLICIES)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    campaign(args.repo.resolve(), args.task, args.policy, args.output.resolve())
