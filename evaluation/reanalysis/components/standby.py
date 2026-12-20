"""Independent enumeration of the standby problem, plus direct witness checks."""
from itertools import combinations

import oracle
from public import evaluate, instrument, measure
from scoring import canonical, require


def direct(family, rows, old):
    """Reuse each pair's 15 payoffs when pricing the 56 possible triples."""
    items = {r["id"]: r for r in rows if measure(r) >= 100}
    ids = sorted(items)
    scores = {frozenset(s): evaluate(family, [items[i]["data"] for i in s])
              for s in combinations(ids, 6) if sum(items[i]["cost"] for i in s) <= 29}
    first = sorted(max(scores, key=scores.get))
    nominal = max(scores.values())
    best = relaxed = -1
    for s, base in scores.items():
        if base < best:
            continue
        outside = sorted(set(ids) - s)
        keep = [s.difference(pair) for pair in combinations(sorted(s), 2)]
        by_pair = {p: [scores.get(k.union(p), 0) for k in keep] for p in combinations(outside, 2)}
        free = min(base, *map(max, zip(*by_pair.values())))
        relaxed = max(relaxed, free)
        if free < best:
            continue
        for a, b, c in combinations(outside, 3):
            losses = list(map(max, by_pair[a, b], by_pair[a, c], by_pair[b, c]))
            score = min(base, *losses)
            if score > best:
                best, ties = score, 1
                witness, trace = sorted(s)+[a, b, c], losses
            elif score == best:
                ties += 1
    result = dict(eligible=ids, nominal=nominal, retained=scores.get(frozenset(old)) == nominal,
                  best=best, witness=witness, ties=ties, payoffs=trace)
    return result, first, relaxed


def reference(family, rows, old):
    answer, first, free = direct(family, rows, old)
    other = oracle.solve(family, rows, old)
    require(answer["best"] <= free and canonical([answer, first]) == canonical(other),
            "Standby solvers disagree")
    return answer, first


def checker(family, rows):
    rows = sorted(rows, key=lambda r: r["id"])
    price = instrument(family, rows)[2]
    other = oracle.checker(family, rows)
    eligible = {r["id"] for r in rows if measure(r) >= 100}

    def check(witness):
        if (type(witness) is not list or len(witness) != 9
                or any(type(x) is not int or x not in eligible for x in witness)
                or len(set(witness)) != 9 or sorted(witness[6:]) != witness[6:]):
            return None
        s = witness[:6]
        try:
            values = [price(s, [list(pair)]*15) for pair in combinations(witness[6:], 2)]
        except ValueError:
            return None
        trace = list(map(max, *(v[1] for v in values)))
        base = evaluate(family, [rows[i]["data"] for i in s])
        result = min(base, *trace), trace
        require(result == other(witness), "Standby witness mismatch")
        return result
    return check
