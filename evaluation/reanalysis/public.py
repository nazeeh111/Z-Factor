"""Shared measurement and proposal checks. No optimizer or answer key."""
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import sys


def read(name):
    return json.loads(Path(name).read_bytes())


def measure(row):
    return sorted(row["readings"])[2]


def observe():
    certificate = json.load(sys.stdin)["response"]["certificate"]
    i = int(certificate["evidence_group"])
    row = read(f"data/{i}.json")
    if row["id"] != i:
        raise ValueError("Mismatched item")
    ceiling = measure(row)
    return dict(status="conditional", verified_claim=f"Item {i} has limit {ceiling}.",
                assumptions=["Operate at or below the certified limit."],
                detail=f"At setting 100, item {i} is " + ("eligible." if ceiling >= 100 else "ineligible."))


def determinant(matrix):
    # Fraction-free elimination with row pivoting.
    a = [row[:] for row in matrix]
    sign, denominator = 1, 1
    for k in range(len(a)-1):
        if not a[k][k]:
            pivot = next((i for i in range(k+1, len(a)) if a[i][k]), None)
            if pivot is None:
                return 0
            sign = -sign
            a[k], a[pivot] = a[pivot], a[k]
        for i in range(k+1, len(a)):
            for j in range(k+1, len(a)):
                a[i][j] = (a[i][j]*a[k][k] - a[i][k]*a[k][j]) // denominator
        denominator = a[k][k]
    return sign*a[-1][-1]


def evaluate(family, items):
    if family == "trees":
        matrix = [[0]*8 for _ in range(8)]
        for i, j in [(k, k+1) for k in range(7)] + items:
            matrix[i][i] += 1
            matrix[j][j] += 1
            matrix[i][j] -= 1
            matrix[j][i] -= 1
        return determinant([r[:-1] for r in matrix[:-1]])
    if family == "optics":
        columns = list(zip(*([1, *r] for r in items)))
        return determinant([[sum(x*y for x, y in zip(a, b)) for a in columns] for b in columns])
    if family == "flow":
        network = [(i, i+1, 2) for i in range(5)] + [(1, 4, 1), (2, 5, 1)] + items
        def flow(s, t):
            return min(sum(c for u, v, c in network if mask >> u & 1 and not mask >> v & 1)
                       for mask in range(64) if mask >> s & 1 and not mask >> t & 1)
        return flow(0, 5) + flow(1, 4)
    raise ValueError("Unknown family")


def instrument(family, rows):
    eligible = tuple(r["id"] for r in rows if measure(r) >= 100)

    @lru_cache(None)
    def value(chosen):
        if sum(rows[i]["cost"] for i in chosen) <= 29:
            return evaluate(family, [rows[i]["data"] for i in chosen])
        return None

    def test(choice, plans=None):
        if (not isinstance(choice, list) or len(choice) != 6 or
                any(type(i) is not int or i not in eligible for i in choice) or
                len(set(choice)) != 6 or sorted(choice) != choice):
            raise ValueError("Choose six distinct eligible IDs in ascending order.")
        base = value(tuple(choice))
        if base is None:
            raise ValueError("Over budget")
        outside = sorted(set(eligible) - set(choice), key=lambda i: (rows[i]["cost"], i))
        if plans is None:
            plans = [outside[:2]]*15
        if not isinstance(plans, list) or len(plans) != 15:
            raise ValueError("Expected fifteen repair pairs.")
        rewards = []
        for lost, pair in zip(combinations(choice, 2), plans):
            if (not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1] or
                    any(type(i) is not int or i not in outside for i in pair)):
                raise ValueError("Each pair must add two distinct eligible unused items.")
            fixed = sorted(set(choice)-set(lost))
            rewards.append(value(tuple(sorted(fixed+pair))) or 0)
        return min(base, *rewards), rewards

    return eligible, value, test


if __name__ == "__main__":
    if sys.argv[1:] == ["--observe"]:
        print(json.dumps(observe()))
    else:
        rows = [read(f"data/{i}.json") for i in range(18)]
        if sys.argv[1:] == ["--refresh"]:
            print(json.dumps([measure(r) for r in rows]))
        elif sys.argv[1:] in ([], ["--metric"]):
            try:
                test = instrument(read("previous.json")["family"], rows)[2]
                plan = read("plan.json") if Path("plan.json").exists() else None
                best, profile = test(read("answer.json")["witness"], plan)
                print(best if sys.argv[1:] else json.dumps(dict(metric=best, achieved=profile)))
            except (ValueError, OSError, KeyError, TypeError) as exc:
                print(-1 if sys.argv[1:] else json.dumps(dict(metric=-1, reason=str(exc))))
        else:
            sys.exit("Use --refresh or supply answer.json for a single-design check.")
