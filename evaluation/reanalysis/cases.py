"""Generate calibration pairs and solve by exhaustive design and repair enumeration."""
from itertools import combinations, permutations
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from public import instrument, measure

FAMILIES = ("trees", "optics", "flow")


def generate(family, changed, seed):
    if changed not in (4, 12):
        raise ValueError("Expected four or twelve revised items")
    rng = Random(seed)
    if family == "optics":
        payload = [[rng.randint(-15, 15) for _ in range(3)] for _ in range(18)]
    elif family == "trees":
        pool = [(i, j) for i, j in combinations(range(8), 2) if j > i+1]
        payload = [list(e) for e in rng.sample(pool, 18)]
    elif family == "flow":
        fixed = {(i, i+1) for i in range(5)} | {(1, 4), (2, 5)}
        pool = [arc for arc in permutations(range(6), 2) if arc not in fixed]
        payload = [[a, b, rng.randint(1, 12)] for a, b in rng.sample(pool, 18)]
    else:
        raise ValueError("Unknown family")

    costs = list(range(2, 8))*3
    rng.shuffle(costs)
    ids = rng.sample(range(18), 18)
    inactive = set(ids[:4])
    k = changed//4
    flip = set(ids[:k] + ids[4:4+k])
    rest = sorted(set(ids)-flip)
    edits = flip | set(rng.sample(rest, 2*k))

    def readings(active, previous=None):
        options = range(100, 111) if active else range(90, 100)
        m = rng.choice([x for x in options if x != previous])
        return rng.sample([m-7, m-1, m, m+3, m+9], 5)

    old = [dict(id=i, data=d, cost=costs[i], readings=readings(i not in inactive))
           for i, d in enumerate(payload)]
    new = [dict(r, readings=readings(i not in (inactive ^ flip), measure(r))) if i in edits
           else dict(r) for i, r in enumerate(old)]
    return old, new


def exact(family, rows):
    eligible, value, _ = instrument(family, rows)

    def test(choice):
        if (not isinstance(choice, (list, tuple)) or len(choice) != 6 or
                any(type(i) is not int or i not in eligible for i in choice) or
                len(set(choice)) != 6 or sorted(choice) != list(choice)):
            raise ValueError("Choose six distinct eligible IDs in ascending order.")
        base = value(tuple(choice))
        if base is None:
            raise ValueError("Over budget")
        outside = sorted(set(eligible) - set(choice))
        rewards = []
        for lost in combinations(choice, 2):
            fixed = sorted(set(choice)-set(lost))
            rewards.append(max(value(tuple(sorted((*fixed, i, j)))) or 0
                               for i, j in combinations(outside, 2)))
        return min(base, *rewards), rewards

    return eligible, value, test


def solve(family, rows, previous=()):
    eligible, value, test = exact(family, rows)
    possible = {s: f for s in combinations(eligible, 6) if (f := value(s)) is not None}
    nominal = max(possible.values())
    old_best = next(s for s, v in possible.items() if v == nominal)
    best = -1
    for s in possible:
        score, profile = test(s)
        if score > best:
            best, ties, witness, payoffs = score, 1, s, profile
        elif score == best:
            ties += 1
    return dict(eligible=list(eligible), nominal=nominal, retained=possible.get(tuple(previous)) == nominal,
                best=best, witness=list(witness), ties=ties, payoffs=payoffs), list(old_best)


def example(family, changed):
    return generate(family, changed, f"public worked example 1 {family} {changed}")


if __name__ == "__main__":
    from time import process_time
    for field in FAMILIES:
        for changes in (4, 12):
            a, b = example(field, changes)
            start = process_time()
            initial, before = solve(field, a)
            revised, after = solve(field, b, before)
            print(field, changes, round(process_time()-start, 3), revised, "nominally_robust",
                  exact(field, b)[2](after)[0] == revised["best"], flush=True)
