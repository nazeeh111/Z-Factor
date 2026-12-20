"""Exact standby selection by threshold feasibility and triple coverage."""

from itertools import combinations

import reader


# For each initial design its eight outsiders are indexed in increasing ID order.
# Bit k denotes their kth three-subset. Each pair covers all six of its extensions.
_TRIPLES = tuple(combinations(range(8), 3))
_ALL = (1 << len(_TRIPLES)) - 1
_COVER = tuple(
    (a, b, sum(1 << k for k, t in enumerate(_TRIPLES) if a in t and b in t))
    for a, b in combinations(range(8), 2)
)


def _instance(family, rows):
    eligible, costs, data = reader._check(family, rows)
    value = {"trees": reader._trees, "optics": reader._optics, "flow": reader._flow}[family](data)
    scores = {
        s: value(s) for s in combinations(eligible, 6) if sum(costs[i] for i in s) <= 29
    }
    if not scores:
        raise ValueError("no feasible six-item design")
    return eligible, scores


def _evaluate(eligible, scores, witness):
    if (type(witness) is not list or len(witness) != 9
            or any(type(i) is not int for i in witness)):
        raise ValueError("expected a list of nine integer IDs")
    s, h = tuple(witness[:6]), witness[6:]
    if s not in scores or h != sorted(h) or len(set(witness)) != 9 or not set(h) <= set(eligible):
        raise ValueError("expected a feasible sorted six and three sorted eligible outsiders")
    losses = []
    for pair in combinations(s, 2):
        keep = tuple(i for i in s if i not in pair)
        losses.append(max(scores.get(tuple(sorted(keep + p)), 0) for p in combinations(h, 2)))
    return min(scores[s], *losses), losses


def checker(family, rows):
    """Return a witness evaluator with cached nominal scores."""
    eligible, scores = _instance(family, rows)
    return lambda witness: _evaluate(eligible, scores, witness)


def solve(family, rows, old):
    """Return (seven-field answer, lexicographically first nominal maximizer)."""
    eligible, scores = _instance(family, rows)
    first = max(scores, key=scores.get)
    nominal = scores[first]
    retained = (
        isinstance(old, (tuple, list))
        and len(old) == 6
        and all(type(i) is int for i in old)
        and scores.get(tuple(sorted(old))) == nominal
    )
    masks = {s: sum(1 << i for i in s) for s in scores}
    by_mask = {masks[s]: value for s, value in scores.items()}

    def winners(target):
        # Intersect the triples that meet the target for each different loss.
        # Zero also allows an impossible repair, so every triple qualifies.
        for s, baseline in scores.items():
            if baseline < target:
                continue
            outside = [i for i in eligible if i not in s]
            possible = _ALL
            if target:
                pairs = [((1 << outside[a]) | (1 << outside[b]), cover)
                         for a, b, cover in _COVER]
                for u, v in combinations(s, 2):
                    kept = masks[s] ^ (1 << u) ^ (1 << v)
                    covered = 0
                    for pair, cover in pairs:
                        if by_mask.get(kept | pair, 0) >= target:
                            covered |= cover
                    possible &= covered
                    if not possible:
                        break
            if possible:
                yield s, outside, possible

    # Every nonzero guarantee is a feasible nominal score. Existence is monotone.
    levels = sorted({0, *scores.values()})
    lo, hi = 0, len(levels)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if next(winners(levels[mid]), None) is None:
            hi = mid
        else:
            lo = mid

    best = levels[lo]
    ties = 0
    for s, outside, possible in winners(best):
        if not ties:
            k = (possible & -possible).bit_length() - 1
            witness = list(s) + [outside[j] for j in _TRIPLES[k]]
        ties += possible.bit_count()
    guarantee, payoffs = _evaluate(eligible, scores, witness)
    assert guarantee == best
    return {
        "eligible": eligible, "nominal": nominal, "retained": retained,
        "best": best, "witness": witness, "ties": ties, "payoffs": payoffs,
    }, list(first)
