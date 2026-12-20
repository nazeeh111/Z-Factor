"""Independently solve both sides of six public examples and try invalid shortcuts."""
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases import FAMILIES, example, measure
from scoring import canonical, check_design, grade, masked, receipt, reference, require


def probe(family, edits):
    old, current = example(family, edits)
    require(sum(a != b for a, b in zip(old, current)) == edits, "Wrong edit count")
    require(sum((measure(a) >= 100) != (measure(b) >= 100) for a, b in zip(old, current)) == edits//2,
            "An input diff silently became the eligibility key")
    _, before = reference(family, old, [])
    target, _ = reference(family, current, before)
    check = check_design(family, current)
    salt = b"public example"
    expected = masked(salt, target)

    def evaluate(data):
        raw = data if isinstance(data, bytes) else canonical(data)
        return grade(expected, receipt(raw, salt, check))

    require(evaluate(target)["complete"], "Solution rejected")
    core = {k: target[k] for k in ("eligible", "nominal", "retained", "best", "witness")}
    require(evaluate(core)["success"] and not evaluate(core)["complete"], "Wrong endpoints")
    inferior = next((list(s) for s in combinations(target["eligible"], 6)
                     if (r := check(s)) and r[0] < target["best"]), None)
    if inferior:
        require(not evaluate(dict(target, witness=inferior))["optimum"], "Borrowed optimum")
        other = dict(witness=inferior, best=check(inferior)[0])
        require(evaluate(other)["supported_value"] and not evaluate(other)["success"], "Partial credit")
    for invalid in (b"", b'{"best":1,"best":2}', b'{"best":NaN}', b"[]" , dict(best=target["best"]),
                    dict(target, retained=int(target["retained"])), dict(target, witness=[1]*6),
                    dict(target, payoffs=target["payoffs"][:-1]), dict(target, best=target["best"]+1),
                    dict(target, eligible=[]), dict(target, ties=target["ties"]+1)):
        require(not evaluate(invalid)["success"], "Unsupported or incomplete answer accepted")
    return dict(field=family, edits=edits, previous=before, answer=target, inferior_control=inferior is not None)


if __name__ == "__main__":
    for f in FAMILIES:
        for n in (4, 12):
            print(json.dumps(probe(f, n), sort_keys=True), flush=True)
