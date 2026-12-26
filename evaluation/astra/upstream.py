"""Optional second check with reviewed upstream code. Run on trusted, pinned checkouts."""
import argparse
import ast
from importlib import import_module
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import ARMS, HERE, TASKS, require, results

MATH = 'f4904da5a481f6d39b4a90ea8855ede1c2e277f9'
AE = '8f447457957deac61e28bf1676746f0753b3b2f8'
BOOKS = {
    'grid': ('subsets_of_the_grid_with_no_isosceles_triangles', 1, ('dist_sq', 'verify_construction')),
    'sphere': ('no_5_on_a_sphere', 1, ('verify_3d_construction',)),
    'disks': ('packing_circles_max_sum_of_radii', 2, ('_circles_overlap', 'check_construction')),
}


def pinned(root, commit):
    def git(*args):
        return subprocess.check_output(['git', '-C', root, *args], text=True).strip()
    require(git('rev-parse', 'HEAD') == commit and not git('status', '--porcelain'), 'Need clean pinned source')


def notebook(root, name):
    # Extract the published verification functions without executing the
    # rest of the notebook (solutions, optional plotting and long searches).
    book, index, functions = BOOKS[name]
    path = root/'experiments'/book/(book+'.ipynb')
    cell = json.loads(path.read_text())['cells'][index]
    tree = ast.parse(''.join(cell['source']))
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in functions]
    require([n.name for n in tree.body] == list(functions), 'Missing verification function')
    env = dict(np=np, itertools=itertools, sqrt=math.sqrt)
    exec(compile(tree, str(path), 'exec'), env)
    return env[functions[-1]]


def evaluate(key, obj, ae):
    if key in BOOKS:
        check = notebook(ae, key)
        if key == 'disks':
            disks = np.array(obj['disks'], dtype=float)
            return check(disks[:, :2], disks[:, 2], 26)['sum_of_radii']
        points = list(map(tuple, obj['points']))
        return len(points) if check(points) else None
    result = import_module('validators.'+TASKS[key]['id']).validate(obj)
    if not result.valid:
        return None
    metrics = result.metrics.get('metrics', result.metrics)
    return metrics[dict(area='min_triangle_area', scope='scope', ruler='basis_size')[key]]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('horizon', type=Path)
    parser.add_argument('alphaevolve', type=Path)
    args = parser.parse_args()
    pinned(args.horizon, MATH)
    pinned(args.alphaevolve, AE)
    sys.path.insert(0, str(args.horizon.resolve()))
    for row in results()[0]:
        for arm in ARMS:
            trial = row[arm]
            if trial['status'] == 'absent':
                continue
            data = json.loads((HERE/'results'/trial['slot']/'certificate.json').read_text())
            got = evaluate(row['task'], data, args.alphaevolve)
            print(trial['slot'], row['task'], got)
            expected = trial['value']
            require((got is None and expected is None) or
                    (got is not None and expected is not None and
                     math.isclose(got, expected, rel_tol=0, abs_tol=1e-12)), 'Upstream disagreement')
