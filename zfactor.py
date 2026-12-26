# MIT License
#
# Copyright (c) 2026 X Factor contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Choose experiments and search designs. The full research CLI loads separately."""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile

try:
    from math import sumprod as _dot
except ImportError:  # Python 3.10–3.11
    from operator import mul

    def _dot(a, b):
        return sum(map(mul, a, b))


@dataclass
class Search:
    best: object
    score: int | float
    leaders: list
    trials: int
    last_gain: int


def _encode(value, *, sort_keys=True):
    return json.dumps(value, sort_keys=sort_keys, separators=(',', ':'), allow_nan=False)


def _save(path, data):
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with stream:
            stream.write(data)
        os.replace(stream.name, path)
    finally:
        Path(stream.name).unlink(missing_ok=True)


def explore(start, propose, score, *, trials, key=None, width=12, seed=0,
            checkpoint=None, scope=None, inputs=()):
    """Maximize a deterministic score. Return None from score for infeasible designs.

    propose(parent, other, rng) may change either copy or return None to skip.
    Keep the best witness per key(witness), defaulting to distinct scores.
    After a miss, give a different leader the first move. The total trials
    include misses but exclude the initial evaluation and checkpoint replay.
    Use pure callbacks, JSON data and one writer per local checkpoint.
    """
    if (any(type(i) is not int for i in (trials, width, seed)) or trials < 0 or width < 1):
        raise ValueError("Use integer seed, nonnegative trials and positive width.")
    path = Path(checkpoint) if checkpoint is not None else None
    files = tuple(map(Path, inputs))
    if path and (not isinstance(scope, str) or not scope.strip()):
        raise ValueError("Give the checkpoint a scope naming the objective and conditions.")
    if files and not path:
        raise ValueError("Inputs bind a checkpoint. Supply checkpoint and scope.")

    def snapshot():
        return {str(f): sha256(f.read_bytes()).hexdigest() for f in files}

    def check_inputs():
        if setup['inputs'] != snapshot():
            raise ValueError("Inputs changed during search.")

    def measure(candidate):
        value = score(candidate)
        if value is None:
            return None
        if type(value) is not int and not (isinstance(value, float) and math.isfinite(value)):
            raise ValueError("Expected a finite score or None.")
        # A numeric tie is a single default cell, including 1 vs 1.0 and signed zero.
        group = int(value) if isinstance(value, float) and value.is_integer() else value
        if key is not None:
            group = key(candidate)
        return dict(candidate=candidate, score=value, group=_encode(group))

    done = last_gain = 0
    pool = []
    previous = None
    if path:
        if os.path.lexists(path) and (path.is_symlink() or not path.is_file()):
            raise ValueError("Use a regular checkpoint file.")
        setup = dict(version=1, scope=scope, seed=seed, width=width,
                     start=sha256(_encode(start).encode()).hexdigest(), inputs=snapshot())
        if path.exists():
            previous = path.read_bytes()
            saved = json.loads(previous)
            if (not isinstance(saved, dict) or set(saved) != {"setup", "trials", "last_gain", "pool"}
                    or _encode(saved["setup"]) != _encode(setup)):
                raise ValueError("Different search or inputs. Use a new checkpoint.")
            done, last_gain = saved.get("trials"), saved.get("last_gain")
            pool = saved.get("pool")
            if (type(done) is not int or type(last_gain) is not int or not 0 <= last_gain <= done <= trials
                    or not isinstance(pool, list) or not 1 <= len(pool) <= width):
                raise ValueError("Invalid checkpoint or trial limit below completed work.")
            for row in pool:
                if (not isinstance(row, dict) or 'candidate' not in row
                        or _encode(measure(row['candidate'])) != _encode(row)):
                    raise ValueError("Saved candidate no longer reproduces. Check the scorer.")
            if (len({r['group'] for r in pool}) != len(pool)
                    or pool != sorted(pool, key=lambda r: -r['score'])):
                raise ValueError("Inconsistent checkpoint leaders.")
            check_inputs()

    def commit():
        nonlocal previous
        if path:
            # A proposal may iterate a mapping in the order it was constructed.
            state = dict(setup=setup, trials=done, last_gain=last_gain, pool=pool)
            data = _encode(state, sort_keys=False).encode()
            if json.loads(data)['pool'] != pool:
                raise ValueError("Use JSON candidates with lists and string keys.")
            check_inputs()
            if (path.read_bytes() if path.exists() else None) != previous:
                raise ValueError("Checkpoint changed during search.")
            _save(path, data)
            previous = data

    if not pool:
        first = measure(deepcopy(start))
        if first is None:
            raise ValueError("Start from a feasible witness.")
        pool.append(first)
        commit()
    while done < trials:
        rng = Random(f'{seed}:{done}')
        left = pool[0]
        right = rng.choice(pool[1:]) if len(pool) > 1 else left
        if (done - last_gain) % 2:
            left, right = right, left
        candidate = propose(deepcopy(left['candidate']), deepcopy(right['candidate']), rng)
        row = measure(candidate) if candidate is not None else None
        done += 1
        if row is not None:
            same = next((r for r in pool if r['group'] == row['group']), None)
            if same is None or row['score'] > same['score']:
                if row['score'] > pool[0]['score']:
                    last_gain = done
                if same is not None:
                    pool.remove(same)
                pool.append(deepcopy(row))
                pool.sort(key=lambda r: -r['score'])
                del pool[width:]
        commit()
    return Search(pool[0]['candidate'], pool[0]['score'], [r['candidate'] for r in pool], done, last_gain)


def _number(value):
    if not isinstance(value, (str, bytes, bool)):
        try:
            number = float(value)
            if math.isfinite(number):
                return number
        except (ValueError, TypeError, OverflowError):
            pass
    raise ValueError("Use finite numeric features and measurements.")


def _scale(row, ranges):
    result = []
    for x, (a, span) in zip(row, ranges, strict=True):
        if not span and x != a:
            raise ValueError("Cannot vary a constant feature in a new prediction.")
        result.append((x-a)/span if span else 0.)
    return tuple(result)


def _kernel(x, z, rate):
    d = rate*math.dist(x, z)
    return (1+d)*math.exp(-d) if d < 750 else 0.


@dataclass
class Surface:
    """A fitted Matérn predictor. The fields suffice to replay a prediction."""
    center: float | None
    ranges: list
    points: list
    weights: list
    rate: float

    def __call__(self, row):
        x = _scale(map(_number, row), self.ranges)
        if self.center is None:
            return None
        return self.center + _dot([_kernel(x, z, self.rate) for z in self.points], self.weights)


@dataclass
class Batch:
    """Ordered recommendations and a predictor fitted to measured rows only."""
    picks: list
    predict: Surface
    exploration: float
    available: int

    @property
    def ids(self):
        return [row['id'] for row in self.picks]


def suggest(designs, measured, *, batch: int = 1, pending=(), minimize: bool = False,
            remaining: int | None = None, exploration: float | None = None) -> Batch:
    """Propose a batch of unmeasured designs. Never runs an experiment.

    Supply {id: numeric features}, {id: observed value} and optional pending
    ids. remaining caps uncommitted tests and reduces exploration toward the
    final batch. An explicit exploration weight overrides that schedule.
    Features are independently range-scaled. Omit outcomes and identifiers.
    predict(row) uses only observed values. Each prediction_rank compares
    one estimate with all available designs before selection. Novelty also
    accounts for pending and earlier picks. It measures design coverage.
    """
    from statistics import fmean, pstdev

    pending = tuple(pending)
    if type(batch) is not int or batch < 0 or type(minimize) is not bool:
        raise ValueError("Use a nonnegative integer batch and a boolean direction.")
    if remaining is not None:
        if type(remaining) is not int or remaining < 0:
            raise ValueError("Remaining must be a nonnegative number of uncommitted tests.")
        batch = min(batch, remaining)
        if exploration is None:
            future = min(3, (remaining-1)//batch) if batch else 0
            exploration = (0., .8, 1.6, 2.4)[future]
    exploration = 1.6 if exploration is None else _number(exploration)
    if exploration < 0:
        raise ValueError("Exploration must be nonnegative.")
    if not designs or (set(measured) | set(pending)) - designs.keys():
        raise ValueError("Supply a nonempty design table containing every measured and pending id.")
    if set(measured).intersection(pending) or len(set(pending)) != len(pending):
        raise ValueError("Pending ids must be distinct and unmeasured.")
    raw = {k: tuple(map(_number, x)) for k, x in designs.items()}
    if len(set(map(len, raw.values()))) != 1 or not next(iter(raw.values())):
        raise ValueError("Each design needs the same positive number of features.")
    ranges = [(min(col), max(col)-min(col)) for col in zip(*raw.values())]
    if any(not math.isfinite(span) for _, span in ranges):
        raise ValueError("Rescale the features to a finite range.")

    points = {k: _scale(row, ranges) for k, row in raw.items()}
    keys = [k for k in designs if k in measured]
    train = [points[k] for k in keys]
    values = [_number(measured[k]) for k in keys]
    try:
        center = fmean(values) if values else 0.
        spread = pstdev(values) if values else 0.
    except OverflowError as error:
        raise ValueError("Rescale the measurements to a finite range.") from error
    targets = [(y-center)/(spread or 1.) for y in values]
    dimension = max(1, sum(span > 0 for _, span in ranges))
    noise = .03  # diagonal regularization in kernel units

    def project(x, basis, rate):
        # Solve L v = k(X,x) using the stored Cholesky rows.
        v = []
        for z, w, inv in basis:
            v.append((_kernel(x, z, rate)-_dot(w, v))*inv)
        return v

    def inverse_pivot(v):
        return 1/math.sqrt(max(noise, 1+noise-_dot(v, v)))

    def fit(length):
        rate = math.sqrt(6/dimension)/length  # Matérn 3/2
        basis, weights = [], []
        for x, y in zip(train, targets):
            v = project(x, basis, rate)
            inv = inverse_pivot(v)
            basis.append((x, v, inv))
            weights.append((y-_dot(v, weights))*inv)
        # Profile likelihood with a fitted signal scale. Use a fixed length
        # until there are at least four readings with nonzero variation.
        loss = 0.
        if spread:
            loss = len(values)*math.log(_dot(weights, weights)/len(values))/2
            loss -= sum(math.log(inv) for _, _, inv in basis)
        return loss, rate, basis, weights

    lengths = (.08, .16, .32, .64, 1.28) if spread and len(values) >= 4 else (.32,)
    _, rate, basis, weights = min(map(fit, lengths), key=lambda row: row[0])
    # One backward solve makes predictions on new designs linear in the
    # number of observations. Pending work must never affect these estimates.
    alpha = weights.copy()
    for i in reversed(range(len(alpha))):
        _, v, inv = basis[i]
        alpha[i] *= inv
        for j, w in enumerate(v):
            alpha[j] -= alpha[i]*w

    surface = Surface(center if values else None, ranges, train, [spread*a for a in alpha], rate)
    seen = set(train) | {points[k] for k in pending}
    eligible = {}
    for k, x in points.items():
        if x not in seen:
            eligible[k] = x
            seen.add(x)
    result = Batch([], surface, exploration if spread else 1., len(eligible))
    if not batch:
        return result
    for k in pending:
        v = project(points[k], basis, rate)
        basis.append((points[k], v, inverse_pivot(v)))

    choices = {}
    for k, x in eligible.items():
        v = project(x, basis, rate)
        choices[k] = (v, _dot(v[:len(weights)], weights))

    # Competition rank in the requested direction. Keep the same tie precision
    # as the acquisition score so a greedy pick cannot appear to skip a winner.
    ranks = {}
    if spread:
        ordered = sorted((round(mean, 12) for _, mean in choices.values()), reverse=not minimize)
        for rank, mean in enumerate(ordered, 1):
            ranks.setdefault(mean, rank)

    def novelty(v):
        return math.sqrt(max(0., 1-_dot(v, v)))

    def priority(k):
        v, mean = choices[k]
        return (-mean if minimize else mean) + result.exploration*novelty(v)

    for step in range(min(batch, len(choices))):
        if not basis and not step:
            centroid = tuple(map(fmean, zip(*(points[i] for i in choices))))
            k = min(choices, key=lambda i: math.dist(centroid, points[i]))
        else:
            k = max(choices, key=lambda i: round(priority(i), 12))
        v, mean = choices.pop(k)
        result.picks.append(dict(id=k, prediction=center+spread*mean if values else None,
                                 prediction_rank=ranks.get(round(mean, 12)),
                                 novelty=novelty(v)))
        if step+1 < batch and choices:
            # Condition the next choice on this location, never on a fabricated label.
            inv = inverse_pivot(v)
            for i, (w, _) in choices.items():
                w.append((_kernel(points[k], points[i], rate)-_dot(v, w))*inv)
    return result


def suggest_cli(argv, prog):
    import argparse
    import csv
    import io
    import sys

    parser = argparse.ArgumentParser(
        prog=prog, formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Plan a batch without changing the input or ordering experiments.",
        epilog=f"""Use {prog} table.csv --batch 4 --remaining 16
Columns must be id, numeric features, score. Use blank for an untested design.
An in-flight design reserves its location with the word pending.

id,speed,depth,score
A,30,2,7.1
B,40,3,pending
C,60,2,

Output is JSON. Use --ids to pipe a one-column CSV to another tool.""")
    parser.add_argument("table", help="CSV path, or - for standard input")
    parser.add_argument("--batch", type=int, default=1, help="Maximum new designs to propose (default 1)")
    parser.add_argument("--remaining", type=int, help="Uncommitted test budget, including this batch")
    parser.add_argument("--minimize", action="store_true", help="Prefer lower scores")
    parser.add_argument("--exploration", type=float, help="Override the novelty weight (0 for greedy)")
    parser.add_argument("--ids", action="store_true", help="Return only selected IDs as CSV")
    args = parser.parse_args(argv)
    path = None if args.table == '-' else Path(args.table)
    try:
        data = path.read_bytes() if path else sys.stdin.buffer.read()
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        labels = [s.strip() for s in next(reader, [])]
        if (len(labels) < 3 or labels[0] != 'id' or labels[-1] != 'score'
                or not all(labels) or len(set(labels)) != len(labels)):
            raise ValueError("Use id, one or more uniquely named numeric features, then score.")
        designs, measured, pending = {}, {}, []
        def number(row, i):
            try:
                return _number(float(row[i]))
            except ValueError:
                raise ValueError(f"Expected a finite number at line {reader.line_num}, column {i+1}.") from None

        for row in reader:
            if not row:
                continue
            if len(row) != len(labels):
                raise ValueError(f"Expected {len(labels)} fields at line {reader.line_num}.")
            key, score = row[0], row[-1].strip()
            if not key.strip() or key in designs:
                raise ValueError(f"Supply a nonempty, unique id at line {reader.line_num}.")
            if not key.isprintable() or key != key.strip():
                raise ValueError(f"Remove padding or control characters from the id at line {reader.line_num}.")
            designs[key] = [number(row, i) for i in range(1, len(labels)-1)]
            if score == 'pending':
                pending.append(key)
            elif score:
                measured[key] = number(row, len(labels)-1)
        plan = suggest(designs, measured, pending=pending, batch=args.batch,
                       remaining=args.remaining, minimize=args.minimize, exploration=args.exploration)
        best = (min if args.minimize else max)(measured, key=measured.get, default=None)
        if path and path.read_bytes() != data:
            raise ValueError("Table changed while planning. Reopen it before using the batch.")
        if args.ids:
            writer = csv.writer(sys.stdout, lineterminator="\n")
            writer.writerow(["id"])
            writer.writerows([i] for i in plan.ids)
            return
        print(json.dumps(dict(input_sha256=sha256(data).hexdigest(), measured=len(measured),
                              available=plan.available,
                              remaining=args.remaining, exploration=plan.exploration,
                              pending=len(pending), direction="min" if args.minimize else "max",
                              best=dict(id=best, score=measured[best]) if measured else None,
                              next=plan.picks), allow_nan=False, indent=2))
    except (OSError, ValueError, ArithmeticError, csv.Error) as exc:
        parser.error(str(exc))


def cli():
    import sys
    if sys.argv[1:2] == ["suggest"]:
        return suggest_cli(sys.argv[2:], "zfactor.py suggest")
    if not Path(__file__).with_name("xfactor.py").is_file():
        if sys.argv[1:] in ([], ["--help"], ["-h"]):
            return suggest_cli(["--help"], "zfactor.py suggest")
        raise SystemExit("Use zfactor.py suggest or get the full Z Factor checkout for research commands.")
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("Plan experiments with  python3 zfactor.py suggest TABLE.csv --batch 4")
        print("For investigations, see ./research --help or the engine commands below.\n")
    from xfactor import cli as run
    run()


if __name__ == "__main__":
    import sys
    if sys.flags.isolated or getattr(sys.flags, "safe_path", False):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    cli()
