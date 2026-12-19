"""Validate the public timing targets and reconstruct paired differences."""
from math import isfinite
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import json
from compare import summary
from cases import example, FAMILIES
from stage import digest
from scoring import canonical, require
from reader import solve


def check(rows):
    targets = []
    for family in FAMILIES:
        for m in (4, 12):
            original, revised = example(family, m)
            earlier, old = solve(family, original, [])
            targets.append((dict(earlier, retained=True), solve(family, revised, old)[0]))
    require([r["arm"] for r in rows[:3]] == ["independent", "direct", "register"], "Missing setup")
    require(rows[1]["checked"] == list(range(6)) and rows[2]["checked"] == [], "Setup changed")
    for row in rows:
        require(all(isfinite(row[k]) and row[k] >= 0 for k in ("cpu", "wall")), "Invalid timing")
    for row in rows[1:]:
        answers = [pair[i in row["changed"]] for i, pair in enumerate(targets)]
        require(row["ok"] is True and row["code"] == 0 and digest(canonical(answers)) == row["target"],
                "Target or verification changed")


if __name__ == "__main__":
    data = [json.loads(line) for line in (HERE/"timings.jsonl").read_bytes().splitlines()]
    summary(data)
    check(data)
    print("Other policy minus selective, four paired differences followed by their median")
    for n in (1, 4):
        groups = {(r["arm"], r["block"]): r for r in data[3:] if len(r["changed"]) == n}
        for method in ("direct", "cache", "all"):
            for kind in ("cpu", "wall"):
                gap = [groups[method, i][kind]-groups["select", i][kind] for i in range(1, 5)]
                print(n, method, kind, *(f"{v:.4f}" for v in [*gap, median(gap)]))
