"""Independent exact evaluator for the six-item two-loss experiment.

Call solve(family, rows, old) with current rows and the previous nominal
witness. Passing old=[] makes retained false. The second return value is
always the current lexicographically first nominal witness.
"""

from collections import deque
from functools import cache
from itertools import combinations

_FIXED = tuple((i, i + 1, 2) for i in range(5)) + ((1, 4, 1), (2, 5, 1))
_FIXED_PAIRS = {(u, v) for u, v, _ in _FIXED}


def _check(family, rows):
    """Check the public instance domain before indexing rows by item ID."""
    if family not in ("trees", "optics", "flow"):
        raise ValueError("unknown family")
    if len(rows) != 18:
        raise ValueError("expected 18 items")

    costs, data, eligible, edges = {}, {}, [], set()
    for row in rows:
        i, cost, readings, payload = (
            row[k] for k in ("id", "cost", "readings", "data")
        )
        if type(i) is not int or not 0 <= i < 18 or i in costs:
            raise ValueError("expected distinct integer IDs 0 through 17")
        if type(cost) is not int or not 2 <= cost <= 7:
            raise ValueError(f"invalid cost for item {i}")
        if len(readings) != 5 or any(type(x) is not int for x in readings):
            raise ValueError(f"invalid readings for item {i}")
        if len(payload) != (2 if family == "trees" else 3) or any(
            type(x) is not int for x in payload
        ):
            raise ValueError(f"invalid data for item {i}")
        if family == "optics":
            if any(abs(x) > 15 for x in payload):
                raise ValueError(f"invalid sensitivity for item {i}")
        else:
            u, v = payload[:2]
            if family == "trees":
                valid = 0 <= u < v < 8 and v - u > 1
            else:
                valid = (
                    0 <= u < 6
                    and 0 <= v < 6
                    and u != v
                    and (u, v) not in _FIXED_PAIRS
                    and 1 <= payload[2] <= 12
                )
            if not valid or (u, v) in edges:
                raise ValueError(f"invalid or duplicate edge for item {i}")
            edges.add((u, v))
        costs[i], data[i] = cost, tuple(payload)
        if sorted(readings)[2] >= 100:
            eligible.append(i)

    if len(eligible) != 14:
        raise ValueError("expected 14 eligible items")
    return sorted(eligible), costs, data


def _trees(data):
    # Each component has its smallest vertex as label. A mandatory edge
    # within a component would close a cycle, so reject that branch.
    def join(partition, u, v):
        x, y = partition[u], partition[v]
        if x == y:
            return None
        if x > y:
            x, y = y, x
        return tuple(x if label == y else label for label in partition)

    @cache
    def complete(partition, i):
        # Delete or contract each of the seven path edges exactly once.
        if i == 7:
            return int(partition == (0,) * 8)
        total = complete(partition, i + 1)
        merged = join(partition, i, i + 1)
        if merged is not None:
            total += complete(merged, i + 1)
        return total

    @cache
    def count(optional):
        partition = tuple(range(8))
        for i in optional:
            partition = join(partition, *data[i])
            if partition is None:
                return 0
        return complete(partition, 0)

    def value(chosen):
        # A spanning tree has exactly one subset of selected optional edges.
        return sum(
            count(t) for k in range(len(chosen) + 1) for t in combinations(chosen, k)
        )

    return value


def _optics(data):
    @cache
    def squared_minor(four):
        # Subtract the first row from the remaining three to remove the
        # intercept column, then square the scalar triple product.
        origin, *rest = (data[i] for i in four)
        (a, b, c), (d, e, f), (g, h, j) = [
            tuple(x - y for x, y in zip(point, origin)) for point in rest
        ]
        return (a * (e * j - f * h) - b * (d * j - f * g) + c * (d * h - e * g)) ** 2

    def value(chosen):
        return sum(squared_minor(four) for four in combinations(chosen, 4))

    return value


def _max_flow(capacity, source, sink):
    # Each call gets fresh residual capacities. A reverse arc can carry
    # both unused original capacity and cancellation of the forward flow.
    residual = [row.copy() for row in capacity]
    total = 0
    while True:
        parent = [-1] * 6
        parent[source] = source
        queue = deque([source])
        while queue and parent[sink] < 0:
            u = queue.popleft()
            for v, available in enumerate(residual[u]):
                if available and parent[v] < 0:
                    parent[v] = u
                    queue.append(v)
        if parent[sink] < 0:
            return total

        amount = sum(capacity[source])
        v = sink
        while v != source:
            u = parent[v]
            amount = min(amount, residual[u][v])
            v = u
        v = sink
        while v != source:
            u = parent[v]
            residual[u][v] -= amount
            residual[v][u] += amount
            v = u
        total += amount


def _flow(data):
    base = [[0] * 6 for _ in range(6)]
    for u, v, capacity in _FIXED:
        base[u][v] = capacity

    def value(chosen):
        network = [row.copy() for row in base]
        for i in chosen:
            u, v, capacity = data[i]
            network[u][v] = capacity
        return _max_flow(network, 0, 5) + _max_flow(network, 1, 4)

    return value


def _repair_index(scores):
    # Bit k represents the kth feasible design, highest value first.
    ranked = sorted(scores, key=lambda s: (-scores[s], s))
    contains = [0] * 18
    for k, design in enumerate(ranked):
        for i in design:
            contains[i] |= 1 << k

    def payoffs(design):
        values = []
        for u, v in combinations(design, 2):
            a, b, c, d = (i for i in design if i != u and i != v)
            keep = contains[a] & contains[b] & contains[c] & contains[d]
            options = keep & ~(contains[u] | contains[v])
            # Every candidate contains the four survivors, excludes both
            # losses and has size six. Its other two IDs must be outsiders.
            if options:
                rank = (options & -options).bit_length() - 1
                values.append(scores[ranked[rank]])
            else:
                values.append(0)
        return values

    return ranked[0], payoffs


def solve(family, rows, old):
    """Return (seven-field answer, nominal witness) for one current instance."""
    eligible, costs, data = _check(family, rows)
    value = {"trees": _trees, "optics": _optics, "flow": _flow}[family](data)
    scores = {
        s: value(s) for s in combinations(eligible, 6) if sum(costs[i] for i in s) <= 29
    }
    if not scores:
        raise ValueError("no feasible six-item design")

    nominal_set, payoffs = _repair_index(scores)
    nominal = scores[nominal_set]
    retained = (
        isinstance(old, (tuple, list))
        and len(old) == 6
        and all(type(i) is int for i in old)
        and scores.get(tuple(sorted(old))) == nominal
    )
    best, ties = -1, 0
    # Insertion order is lexicographic. Keep the first witness of each value.
    for design, baseline in scores.items():
        losses = payoffs(design)
        guaranteed = min(baseline, min(losses))
        if guaranteed > best:
            best, witness, ties, trace = guaranteed, design, 1, losses
        elif guaranteed == best:
            ties += 1

    answer = {
        "eligible": eligible,
        "nominal": nominal,
        "retained": retained,
        "best": best,
        "witness": list(witness),
        "ties": ties,
        "payoffs": trace,
    }
    return answer, list(nominal_set)
