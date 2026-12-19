"""Check structural feasibility over cost multisets only. No trial inputs are used."""

from collections import Counter
from itertools import combinations, combinations_with_replacement
from math import comb, factorial, prod


def minimum_budget(costs):
    """Minimum budget allowing some six to survive every pair loss."""
    return max(sum(costs[1:7]), costs[0] + sum(costs[3:8]))


def scan_partitions(costs):
    """For eight cheapest rows, inspect all choices of two reserves."""
    total = sum(costs[:8])
    best = total
    for i, j in combinations(range(8), 2):
        a = next(k for k in range(3) if k != i and k != j)
        b = next(k for k in range(a + 1, 4) if k != i and k != j)
        initial = total - costs[i] - costs[j]
        worst_after_loss = total - costs[a] - costs[b]
        best = min(best, max(initial, worst_after_loss))
    return best


def main():
    profiles = 0
    counts = Counter()
    for costs in combinations_with_replacement(range(2, 8), 14):
        profiles += 1
        weight = factorial(14) // prod(factorial(v) for v in Counter(costs).values())
        required = minimum_budget(costs)
        assert required == scan_partitions(costs)
        if sum(costs[:6]) > 29:
            counts["infeasible"] += weight
        elif required > 29:
            counts["zero forced by cost"] += weight
        else:
            counts["repairable"] += weight
    assert profiles == comb(19, 5) and sum(counts.values()) == 6**14
    # The largest coordinatewise first eight arise by removing the four cheapest.
    worst = sorted(list(range(2, 8))*3)[4:]
    assert minimum_budget(worst) == scan_partitions(worst) == 26
    assert sum(worst[2:8]) == 27
    print(profiles, "sorted cost profiles checked")
    print("Assuming independent uniform costs from 2 through 7")
    for label in ("infeasible", "zero forced by cost", "repairable"):
        print(label, counts[label], "/", 6**14)
    for k in (1, 3):
        print("Old six survive", k, "uniform removals", comb(8, k), "/", comb(14, k))


if __name__ == "__main__":
    main()
