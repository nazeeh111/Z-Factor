"""Regenerate six public standby optima and test incomplete corrections."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiment import HERE
from cases import example
from scoring import canonical, grade, masked, receipt, require
from standby import checker, direct
import oracle


def verify(record):
    family, edits = record["field"], record["edits"]
    rows = example(family, edits)[1]
    old = record["previous"]
    target, first, relaxed = direct(family, rows, old)
    require(canonical([target, first]) == canonical(oracle.solve(family, rows, old)), "Different optima")
    require(relaxed == record["answer"]["best"] >= target["best"], "Free-repair benchmark changed")
    salt, check = b"public-standbys", checker(family, rows)
    truth = masked(salt, target)

    def assess(answer):
        return grade(truth, receipt(canonical(answer), salt, check))

    require(assess(target)["complete"], "Answer rejected")
    require(not assess(record["answer"])["success"], "Free-repair answer accepted")
    for field in ("ties", "best"):
        require(not assess(dict(target, **{field: target[field]+1}))["success"], "Wrong count or guarantee")
    w = target["witness"]
    for bad in (w[:6], w[:8]+w[:1], w[:6]+w[6:][::-1], [False]+w[1:]):
        require(not assess(dict(target, witness=bad))["success"], "Invalid standby witness")
    return dict(field=family, edits=edits, unrestricted=relaxed, answer=target)


if __name__ == "__main__":
    for line in (HERE.parent/"examples.jsonl").read_bytes().splitlines():
        print(json.dumps(verify(json.loads(line)), sort_keys=True), flush=True)
