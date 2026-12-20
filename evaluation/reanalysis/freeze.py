"""Controller operations. Keep the store private, including after publication."""
import argparse
import json
import os
from pathlib import Path
from random import Random
import secrets
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from cases import generate, FAMILIES
from scoring import canonical, masked, reference, require
from stage import build, digest, prepare, write, RELEASES, AUTO, METHODS

SCHEDULE = 19071241
EARLY, BUDGET, CPU = 240, 720, 45


def read(path):
    return json.loads(path.read_bytes())


def cases():
    return {f"{kind}-{count}-{j}": (kind, count)
            for kind in FAMILIES for count in (4, 12) for j in (1, 2)}


def order():
    generator = Random(SCHEDULE)
    result = []
    for repeat in (1, 2):
        labels = list(cases())
        generator.shuffle(labels)
        for label in labels:
            arms = list(METHODS)
            generator.shuffle(arms)
            for arm in arms:
                index = len(result)
                key = digest(f"reanalysis/{index}".encode())[:12]
                result.append(dict(id=key, wave=index//4+1, case=label, repeat=repeat, arm=arm))
    return result


def derive(secret, label, key):
    return bytes.fromhex(digest(secret + canonical([label, key])))


def inputs(secret, label):
    family, count = cases()[label]
    return generate(family, count, derive(secret, label, "data"))


def freeze(root, *, plan=None, followup=reference):
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    path = root/"private.seed"
    if not path.exists():
        require(not list(root.iterdir()), "Seed missing from an existing run")
        with path.open("xb") as out:
            out.write(secrets.token_bytes(32))
    secret = path.read_bytes()
    require(len(secret) == 32, "Invalid private seed")
    if plan is None:
        plan = dict(allocation=order(), methods=dict(RELEASES, auto=AUTO["commit"]),
                    limits=dict(early=EARLY, wall=BUDGET, cpu=CPU))
    lock = dict(plan, seed_commitment=digest(secret), cases={})
    for label, (family, edits) in cases().items():
        old, new = inputs(secret, label)
        salt = derive(secret, label, "mask")
        earlier = root/"originals"/label
        cache = root/f"{label}.json"
        if not cache.exists():
            start = time.monotonic(), os.times()
            initial, previous = reference(family, old, [])
            outcome, _ = followup(family, new, previous)
            if not (earlier/"cold.json").exists():
                build(earlier, family, old, new)
            require(read(earlier/"current.json") == new and read(earlier/"previous.json")["rows"] == old,
                    "Original handoff changed")
            require(read(earlier/"previous.json")["witness"] == previous, "Original witness mismatch")
            end = os.times()
            write(cache, dict(field=family, edits=edits, inputs=digest(canonical([old, new])),
                              previous=masked(salt, initial), expected=masked(salt, outcome),
                              cold=read(earlier/"cold.json"), wall=time.monotonic()-start[0],
                              cpu=end.user+end.system-start[1].user-start[1].system))
        lock["cases"][label] = read(cache)
        require(lock["cases"][label]["inputs"] == digest(canonical([old, new])), "Draw changed")
        print("Committed", label, flush=True)
    if (root/"lock.json").exists():
        require(read(root/"lock.json") == lock, "Different allocation or commitments")
    else:
        write(root/"lock.json", lock)


def stage(root, alternative, start, stop, *, schedule=order, build_desk=prepare):
    lock = read(root/"lock.json")
    require(schedule() == lock["allocation"], "Allocation changed")
    for row in schedule():
        if not start <= row["wave"] <= stop:
            continue
        key, label = row["id"], row["case"]
        manifest = root/f"{key}.desk"
        if manifest.exists():
            continue
        dest = root/"desks"/key
        earlier = root/"originals"/label
        initial, current = read(earlier/"previous.json")["rows"], read(earlier/"current.json")
        require(digest(canonical([initial, current])) == lock["cases"][label]["inputs"], "Lost original inputs")
        before = time.monotonic(), os.times()
        files = build_desk(dest, earlier, row["arm"], alternative)
        end = os.times()
        setup = (sum(end[:4])-sum(before[1][:4]))
        write(manifest, dict(files=files, setup_cpu=setup, setup_wall=time.monotonic()-before[0]))
        print(row["wave"], key, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("store", type=Path)
    p.add_argument("--stage", type=int, nargs=2, metavar=("FIRST", "LAST"))
    p.add_argument("--alternative", type=Path)
    args = p.parse_args()
    if args.stage:
        stage(args.store.resolve(), args.alternative, *args.stage)
    else:
        freeze(args.store.resolve())
