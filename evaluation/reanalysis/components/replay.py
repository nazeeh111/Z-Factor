"""Reconstruct the factorial follow-up from the masked records, with no participant material."""
import gzip
from itertools import product
import json
from pathlib import Path
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiment import ARMS, cases, HERE, order, read, require, SECONDS, validate
from analysis import aggregate, decode
from scoring import FIELDS, grade
from integrity import validate_series


def trial(truth, record):
    closed = record["closed"]
    require(closed is None or 0 <= closed <= SECONDS, "Closure after deadline")
    require(all(f["elapsed"] <= SECONDS for f in record["snapshots"]), "Late observation")
    if record.get("invalid"):
        require(not record["snapshots"] and closed is None, "Invalid slot with evidence")
    row = decode(truth, record)
    row["wall"] = SECONDS if closed is None else closed
    row["first"] = min(SECONDS, row["first"])
    row["hit"] = any(grade(truth, f)["success"] for f in record["snapshots"])
    row["lost"] = row["hit"] and not row["success"]
    return row


def effects(values):
    # Twice the within-case mean saving, in integer microseconds.
    contrasts = {}
    for c, times in values.items():
        d, ds, r, rs = (round(times[arm]*1_000_000) for arm in ARMS)
        contrasts[c] = (d-ds+r-rs, d-r+ds-rs, r-rs-d+ds)
    skill = [pair[0] for pair in contrasts.values()]
    extreme = sum(abs(sum(a*b for a, b in zip(sign, skill))) >= abs(sum(skill))
                  for sign in product((-1, 1), repeat=len(skill)))
    return dict(skill_s=mean(skill)/2e6,
                refresh_s=mean(x[1] for x in contrasts.values())/2e6,
                interaction_s=mean(x[2] for x in contrasts.values())/1e6,
                skill_case_s={c: x[0]/2e6 for c, x in contrasts.items()},
                omit_field_s={f: mean(x[0] for c, x in contrasts.items() if cases()[c][0] != f)/2e6
                              for f in ("flow", "trees", "optics")},
                two_sided=extreme/2**len(skill))


def summarize(lock, observations):
    validate(lock)
    validate_series(lock, observations)
    slots = order()
    require([r["id"] for r in observations] == [s["id"] for s in slots], "Changed assignment")
    by_slot = {(s["case"], s["arm"]): trial(lock["cases"][s["case"]]["expected"], r)
               for s, r in zip(slots, observations, strict=True)}
    totals = {}
    for arm in ARMS:
        rows = [by_slot[c, arm] for c in cases()]
        totals[arm] = aggregate(rows)
        del totals[arm]["early"]  # There is just one deadline.
        for key in ("hit", "lost"):
            totals[arm][key] = sum(row[key] for row in rows)
    first = {c: {arm: by_slot[c, arm]["first"] for arm in ARMS} for c in cases()}
    return dict(conditions=totals, seconds=first, contrasts=effects(first))


def controls():
    times = {c: dict(D=90, DS=60, R=80, RS=70) for c in cases()}
    result = effects(times)
    require((result["skill_s"], result["refresh_s"], result["interaction_s"],
             result["two_sided"]) == (20, 0, -20, 2/4096), "Sign, scale or test changed")
    require(effects({c: dict.fromkeys(ARMS, 240) for c in cases()})["two_sided"] == 1, "All tied")
    missing = trial(dict.fromkeys(FIELDS, "x"),
                    dict(events=[], closed=None, snapshots=[], invalid=True))
    require((missing["wall"], missing["first"], missing["cpu"], missing["hit"]) ==
            (240, 240, 45, False), "Missing attempt excluded")
    for wrong in [dict(closed=241, snapshots=[]), dict(closed=None, snapshots=[dict(elapsed=241)])]:
        try:
            trial({}, wrong)
        except ValueError:
            continue
        raise ValueError("Late evidence accepted")


if __name__ == "__main__":
    controls()
    if sys.argv[1:] == ["--test"]:
        print("Component comparison controls passed")
    else:
        with gzip.open(HERE/"receipts.jsonl.gz") as data:
            result = summarize(read(HERE/"lock.json"), [json.loads(r) for r in data])
        if (HERE/"results.json").exists():
            require(read(HERE/"results.json") == result, "Recomputed comparison changed")
        print(json.dumps(result, sort_keys=True, indent=2))
