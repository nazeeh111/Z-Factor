"""Recompute six exact designs under four scripted reuse policies, without a model."""
import json
from math import isfinite
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cases import example, FAMILIES, solve
from scoring import canonical, require, unique
from reader import solve as solve_other
from stage import digest, engine, RELEASES, write

ARMS = ("direct", "cache", "select", "all")


def elapsed(start):
    end = os.times()
    return dict(wall=round(time.perf_counter()-start[0], 6), cpu=round(sum(end[:4])-start[1], 6))


def trial(root, arm, expected, changed, out, block):
    start = time.perf_counter(), sum(os.times()[:4])
    run = subprocess.run([sys.executable, "-IBS", "worker.py", arm], cwd=root, capture_output=True)
    observed = elapsed(start)
    result = {}
    if not run.returncode:
        try:
            value = json.loads(run.stdout, object_pairs_hook=unique)
            canonical(value)
            if type(value) is dict:
                result = value
        except (TypeError, ValueError, RecursionError):
            pass
    actual = canonical(result.get("answers"))
    targets = {"register": [], "cache": changed, "select": changed}
    ok = actual == canonical(expected) and canonical(result.get("checked")) == canonical(
        targets.get(arm, list(range(6))))
    row = dict(block=block, changed=changed, arm=arm, code=run.returncode, ok=ok,
               target=digest(canonical(expected)), observed=digest(actual) if "answers" in result else None,
               checked=result.get("checked"), **observed)
    print(json.dumps(row, sort_keys=True), file=out, flush=True)
    if run.returncode:
        sys.stderr.buffer.write(run.stderr[-600:])
    return result, ok


def experiment(folder, out):
    earlier = folder/"baseline"
    earlier.mkdir()
    engine(RELEASES["current"], earlier/"engine")
    shutil.copyfile(HERE/"worker.py", earlier/"worker.py")
    shutil.copyfile(HERE.parent/"reader.py", earlier/"reader.py")
    old, new, replacements = [], [], []
    start = time.perf_counter(), sum(os.times()[:4])
    for family in FAMILIES:
        for edits in (4, 12):
            a, b = example(family, edits)
            initial, first = solve(family, a)
            before = dict(family=family, rows=a, previous=first)
            old.append(dict(initial, retained=True))
            new.append(solve(family, b, first)[0])
            replacements.append(dict(before, rows=b))
            write(earlier/f"{len(old)-1}.json", before)
    print(json.dumps(dict(arm="independent", **elapsed(start))), file=out, flush=True)
    cache, ready = trial(earlier, "direct", old, [], out, 0)
    require(ready and trial(earlier, "register", old, [], out, 0)[1], "Cannot reproduce earlier work")
    write(earlier/"previous.json", cache)
    original = json.loads((earlier/"run/state.json").read_bytes())
    ok = True
    for b, offset in enumerate((0, 2, 4, 5)):
        for n in (1, 4):
            changed = sorted((offset+i) % 6 for i in range(n))
            target = [new[i] if i in changed else old[i] for i in range(6)]
            for arm in ARMS[b:]+ARMS[:b]:
                with TemporaryDirectory() as td:
                    work = Path(td).resolve()
                    shutil.copytree(earlier, work, dirs_exist_ok=True)
                    write(work/"run/state.json", dict(original, cwd=str(work)))
                    for i in changed:
                        write(work/f"{i}.json", replacements[i])
                    _, match = trial(work, arm, target, changed, out, b+1)
                    ok = ok and match
    require(ok, "One or more scripted calculations failed")


def check(rows):
    # The original 35-row file logged equality but only the expected digest.
    # Every fresh measurement must also retain the worker's result digest.
    if any("observed" not in r for r in rows[1:]):
        data = (HERE/"timings.jsonl").read_bytes()
        require(digest(data) == "c423ca52e3686e05e393c7b55ddf777fdf05056a77fecdd1d9b81fb9adebca7d"
                and canonical(rows) == canonical([json.loads(line) for line in data.splitlines()]),
                "Missing observed result")
    require(all(r["code"] == 0 and r["ok"] is True and r.get("observed", r["target"]) == r["target"]
                for r in rows[1:]), "Failed or inconsistent result")
    require(all(r["block"] == 0 and r["changed"] == [] for r in rows[1:3]), "Unexpected baseline")
    targets = []
    for family in FAMILIES:
        for m in (4, 12):
            original, revised = example(family, m)
            earlier, old = solve_other(family, original, [])
            targets.append((dict(earlier, retained=True), solve_other(family, revised, old)[0]))
    require([r["arm"] for r in rows[:3]] == ["independent", "direct", "register"], "Missing setup")
    require(rows[1]["checked"] == list(range(6)) and rows[2]["checked"] == [], "Setup changed")
    for row in rows:
        require(all(isfinite(row[k]) and row[k] >= 0 for k in ("cpu", "wall")), "Invalid timing")
    for row in rows[1:]:
        answers = [pair[i in row["changed"]] for i, pair in enumerate(targets)]
        require(digest(canonical(answers)) == row["target"], "Target changed")


def summary(rows):
    require(len(rows) == 35, "Incomplete block")
    check(rows)
    for i, start in enumerate((0, 2, 4, 5)):
        for j, n in enumerate((1, 4)):
            pos = 3 + i*8 + j*4
            group = rows[pos:pos+4]
            require([r["arm"] for r in group] == list(ARMS[i:]+ARMS[:i]), "Wrong order")
            require(len({r["target"] for r in group}) == 1, "Answers differ")
            changed = sorted((start+k) % 6 for k in range(n))
            for r in group:
                expected = changed if r["arm"] in ("select", "cache") else list(range(6))
                require(r["changed"] == changed and r["checked"] == expected and r["block"] == i+1,
                        "Wrong computation")
    for n in (1, 4):
        for arm in ARMS:
            group = [r for r in rows[3:] if len(r["changed"]) == n and r["arm"] == arm]
            print(n, arm, *(round(median(r[k] for r in group), 5) for k in ("cpu", "wall")))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        path = Path(sys.argv[1])
        with path.open("x") as out, TemporaryDirectory() as td:
            experiment(Path(td).resolve(), out)
    else:
        path = HERE/"timings.jsonl"
    summary([json.loads(line, object_pairs_hook=unique) for line in path.read_bytes().splitlines()])
