"""Controller-only measurement and masked evidence export after all assignments close."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from evaluation.frontiers.continuations import work
from freeze import BUDGET, CPU, derive, inputs, order, read
from scoring import canonical, check_design, masked, receipt, reference, require
from stage import digest, immutable


def observations(root, key):
    """Resolve command prefixes without using successful future work to fill an earlier gap."""
    desk = root/"desks"/key
    clock = read(desk/"clock.json")
    require((clock["budget"], clock["cpu"]) == (BUDGET, CPU), "Clock changed")
    events = (desk/"events.jsonl").read_bytes()
    prefix = {}
    log = []
    start = b""
    for raw in events.splitlines(keepends=True):
        start += raw
        log.append(json.loads(raw))
        prefix[digest(start)] = len(log)
    usage = work.meter(events, cap=CPU)
    snapshots = []
    prior = 0
    for row in (desk/"observations/answers.jsonl").read_bytes().splitlines():
        frame = json.loads(row)
        pos = prefix[frame["events"]]
        require(pos >= prior and log[pos-1]["kind"] == "exit", "Unbound answer")
        prior = pos
        elapsed = frame["elapsed"]
        require(elapsed >= log[pos-1]["elapsed"] and
                (pos == len(log) or elapsed <= log[pos]["elapsed"]), "Clock sequence")
        if elapsed > BUDGET:
            continue
        if any(t is not None and elapsed >= t for t in
               (usage["overrun_since"], usage["active_since"], usage["forced_since"])):
            continue
        snapshots.append((elapsed, pos, bytes.fromhex(frame["answer"])))
    elapsed = read(desk/"DONE")["elapsed"] if (desk/"DONE").exists() else None
    closed = (elapsed is not None and log[-1]["kind"] == "finish" and
              log[-1]["elapsed"] <= elapsed <= BUDGET and usage["cpu_s"] <= CPU and not usage["censored"])
    require(closed or time.monotonic() >= clock["start"]+BUDGET, "Window has not ended")
    return snapshots, log, elapsed if closed else None


def collect(root, row, check, salt):
    label, arm, key = row["case"], row["arm"], row["id"]
    desk = root/"desks"/key
    setup = read(root/f"{key}.desk")
    require(setup["files"] == immutable(desk), "Inputs or control changed")
    previous = read(desk/"previous.json")
    changed = [i+1 for i, r in enumerate(read(desk/"current.json")) if previous["rows"][i] != r]
    typed = ["METHOD.md", "question.md"]
    if arm in ("current", "prior"):
        typed += ["engine/.agents/skills/z-factor/SKILL.md"]
        expected = changed
    else:
        if arm == "auto":
            typed += ["method/SKILL.md", "method/autoresearch.md"]
        expected = list(range(1, 19))
    volumes = [(desk/f).read_bytes() for f in typed]
    solver = desk/"solve.py"
    result = dict(id=key, setup_cpu=setup["setup_cpu"], setup_wall=setup["setup_wall"],
                  instructions_bytes=sum(map(len, volumes)),
                  solver_bytes=solver.stat().st_size if solver.is_file() and not solver.is_symlink() else None,
                  loop_log=any((desk/"autoresearch").rglob("*.tsv")))
    try:
        import tiktoken
    except ImportError:
        pass
    else:
        enc = tiktoken.get_encoding("o200k_base")
        result["instructions_tokens"] = sum(len(enc.encode_ordinary(b.decode())) for b in volumes)
    refresh = desk/"observations/refresh.json"
    refreshed = False
    if refresh.is_file() and (desk/"limits.json").exists():
        limits = [sorted(r["readings"])[2] for r in read(desk/"current.json")]
        refreshed = read(refresh)["selected"] == expected and read(desk/"limits.json") == limits
    frames, events, closed = observations(root, key)
    results = []
    for elapsed, pos, data in frames:
        results.append(dict(elapsed=elapsed, events=pos, size=len(data), **receipt(data, salt, check)))
    return dict(result, refreshed=refreshed, closed=closed, events=events, snapshots=results)


def export(root, destination):
    private = (root/"private.seed").read_bytes()
    lock = read(root/"lock.json")
    require(lock["seed_commitment"] == digest(private) and order() == lock["allocation"], "Wrong study")
    started = os.times(), time.monotonic()
    records = {}
    for label, case in lock["cases"].items():
        family = case["field"]
        old, new = inputs(private, label)
        require(digest(canonical([old, new])) == case["inputs"], "Reconstruction failed")
        salt = derive(private, label, "mask")
        first, before = reference(family, old, [])
        answer, _ = reference(family, new, before)
        require(masked(salt, first) == case["previous"] and masked(salt, answer) == case["expected"],
                "Changed assessment")
        check = check_design(family, new)
        for row in order():
            if row["case"] != label:
                continue
            try:
                outcome = collect(root, row, check, salt)
            except (OSError, KeyError, TypeError, ValueError) as error:
                # Keep the slot. Investigate controller errors without inspecting participant strategies.
                print(row["id"], type(error).__name__, str(error), file=sys.stderr)
                outcome = dict(id=row["id"], invalid=True, events=[], snapshots=[], closed=None)
            records[row["id"]] = outcome
        print("Checked", label, flush=True)
    with destination.open("xb") as out:
        for assigned in order():
            out.write(canonical(records[assigned["id"]])+b"\n")
    print("Regrading CPU and wall seconds", sum(os.times()[:4])-sum(started[0][:4]),
          time.monotonic()-started[1])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("store", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    export(args.store.resolve(), args.output)
