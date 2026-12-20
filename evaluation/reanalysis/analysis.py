"""Replay masked scientific predicates, costs, and paired comparisons with the standard library."""
import gzip
from itertools import product
import json
from math import isfinite
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
from evaluation.frontiers.continuations.work import meter
from freeze import order, read, EARLY, BUDGET, CPU, cases
from scoring import canonical, grade, require
from stage import METHODS, RELEASES, AUTO


def released(source=HERE):
    lock = read(source/"lock.json")
    require(lock["methods"] == dict(RELEASES, auto=AUTO["commit"]), "Wrong methods")
    require(lock["limits"] == dict(early=EARLY, wall=BUDGET, cpu=CPU), "Budgets changed")
    require(lock["allocation"] == order() and set(lock["cases"]) == set(cases()), "Allocation changed")
    for label, (family, edits) in cases().items():
        task = lock["cases"][label]
        require((task["field"], task["edits"]) == (family, edits), "Changed case")
    with gzip.open(source/"receipts.jsonl.gz", "rb") as data:
        rows = [json.loads(line) for line in data]
    require([r["id"] for r in rows] == [a["id"] for a in order()], "Missing or reordered trials")
    return lock, rows


def decode(truth, r):
    log = r["events"]
    active = meter(b"\n".join(map(canonical, log)), cap=CPU)
    closed = r["closed"]
    if closed is not None:
        require(not active["censored"] and active["cpu_s"] <= CPU and log[-1]["kind"] == "finish"
                and log[-1]["elapsed"] <= closed <= BUDGET, "Invalid closed window")
    last = 0
    times = []
    for frame in r["snapshots"]:
        t = frame["elapsed"]
        p = frame["events"]
        require(0 < p <= len(log) and last <= t <= BUDGET and log[p-1]["kind"] == "exit"
                and log[p-1]["elapsed"] <= t and (p == len(log) or t <= log[p]["elapsed"]), "Late snapshot")
        for field in ("overrun_since", "active_since", "forced_since"):
            require(active[field] is None or t < active[field], "Over-budget observation")
        last = t
        times.append((t, grade(truth, frame)))
    empty = grade(truth, {"submitted": {}})
    early = next((g["success"] for t, g in reversed(times) if t <= EARLY), False)
    final = times[-1][1] if times else empty
    exits = [e for e in log if e["kind"] == "exit"]
    first = next((t for t, g in times if g["success"]), BUDGET)
    return dict(final, early=early, first=first, finished=closed is not None,
                wall=BUDGET if closed is None else closed, cpu=CPU if closed is None else active["cpu_s"],
                cpu_observed=active["cpu_s"], calls=active["launches"], errors=active["failures"],
                refresh_cpu=exits[0]["cpu"] if exits else None,
                refresh_wall=exits[0]["wall"] if exits else None, refreshed=r.get("refreshed", False),
                invalid=r.get("invalid", False), loop_log=r.get("loop_log", False),
                setup_cpu=r.get("setup_cpu"), setup_wall=r.get("setup_wall"),
                instructions_bytes=r.get("instructions_bytes"), instructions_tokens=r.get("instructions_tokens"))


def aggregate(rows):
    total = dict(n=len(rows))
    for key in ("early", "success", "complete", "reconciled", "optimum", "supported_value", "incorrect",
                "malformed", "finished", "refreshed", "invalid", "loop_log", "errors", "calls"):
        total[key] = sum(r[key] for r in rows)
    for key in ("wall", "cpu", "cpu_observed", "first", "setup_cpu", "setup_wall", "refresh_cpu",
                "refresh_wall", "instructions_bytes", "instructions_tokens"):
        entries = [r[key] for r in rows if r[key] is not None]
        require(all(isfinite(e) and e >= 0 for e in entries), "Invalid cost")
        total[key] = round(sum(entries), 6) if len(entries) == len(rows) else None
    total["mean_wait"] = round(total["first"]/len(rows), 3)
    for key in ("wall", "cpu"):
        total[key+"_per_result"] = round(total[key]/total["success"], 4) if total["success"] else None
    return total


def compare(rows, b, key="success"):
    by_trial = {(r["case"], r["repeat"], r["arm"]): r[key] for r in rows}
    differences = {c: [by_trial[c, i, "current"] - by_trial[c, i, b] for i in (1, 2)] for c in cases()}
    flat = sum(differences.values(), [])
    signed = {c: mean(v) for c, v in differences.items()}
    observed = abs(sum(signed.values()))
    # Swap the labels jointly across both repeats within each case.
    tail = sum(abs(sum(a*b for a, b in zip(signs, signed.values()))) >= observed
               for signs in product((-1, 1), repeat=len(signed)))
    omit = {field: mean(x for c, x in signed.items() if cases()[c][0] != field)
            for field in ("trees", "optics", "flow")}
    return dict(wins=flat.count(1), ties=flat.count(0), losses=flat.count(-1), difference=mean(flat),
                case_effects=signed, leave_out=omit, two_sided=tail/2**len(signed))


def analyze(lock, evidence):
    require(len(evidence) == len(order()), "Incomplete series")
    rows = [dict(a, **decode(lock["cases"][a["case"]]["expected"], r))
            for a, r in zip(order(), evidence)]
    def table(items):
        return {arm: aggregate([r for r in items if r["arm"] == arm]) for arm in METHODS}
    return dict(overall=table(rows),
                loads={str(n): table([r for r in rows if cases()[r["case"]][1] == n]) for n in (4, 12)},
                fields={f: table([r for r in rows if cases()[r["case"]][0] == f])
                        for f in ("trees", "optics", "flow")},
                pairs={arm: compare(rows, arm) for arm in METHODS if arm != "current"},
                early=compare(rows, "native", "early"), complete=compare(rows, "native", "complete"))


if __name__ == "__main__":
    summary = analyze(*released())
    if (HERE/"results.json").exists():
        require(canonical(summary) == canonical(read(HERE/"results.json")), "Regenerated report changed")
    print(json.dumps(summary, sort_keys=True, indent=2))
