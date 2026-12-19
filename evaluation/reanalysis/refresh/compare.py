"""Recompute six exact designs under four scripted reuse policies, without a model."""
import json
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
from scoring import canonical, require
from stage import digest, engine, RELEASES, write

ARMS = ("direct", "cache", "select", "all")


def elapsed(start):
    end = os.times()
    return dict(wall=round(time.perf_counter()-start[0], 6), cpu=round(sum(end[:4])-start[1], 6))


def trial(root, arm, expected, changed, out, block):
    start = time.perf_counter(), sum(os.times()[:4])
    run = subprocess.run([sys.executable, "-IBS", "worker.py", arm], cwd=root, capture_output=True)
    observed = elapsed(start)
    result = json.loads(run.stdout) if run.returncode == 0 else {}
    same = canonical(result.get("answers")) == canonical(expected)
    targets = {"register": [], "cache": changed, "select": changed}
    ok = same and result["checked"] == targets.get(arm, list(range(6)))
    row = dict(block=block, changed=changed, arm=arm, code=run.returncode, ok=ok,
               target=digest(canonical(expected)), checked=result.get("checked"), **observed)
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


def summary(rows):
    require(len(rows) == 35 and all(r.get("ok", True) for r in rows), "Incomplete block")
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
    summary([json.loads(line) for line in path.read_bytes().splitlines()])
