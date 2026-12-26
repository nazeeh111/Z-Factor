"""Small, resumable searches for a native agent. The research CLI loads separately."""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile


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


def cli():
    from xfactor import cli as run
    run()


if __name__ == "__main__":
    import sys
    if sys.flags.isolated or getattr(sys.flags, "safe_path", False):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    cli()
