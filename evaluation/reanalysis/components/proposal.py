"""Public score for one proposed standby design. No optimization."""
from itertools import combinations
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from public import instrument, read


def score():
    rows = read("current.json")
    eligible, price, _ = instrument(read("previous.json")["family"], rows)
    w = read("answer.json")["witness"]
    if (type(w) is not list or len(w) != 9 or any(type(i) is not int or i not in eligible for i in w)
            or len(set(w)) != 9 or w[:6] != sorted(w[:6]) or w[6:] != sorted(w[6:])):
        raise ValueError("Give six sorted IDs followed by three sorted standbys, distinct and eligible.")
    s, h = w[:6], w[6:]
    initial = price(tuple(s))
    if initial is None:
        raise ValueError("Over budget")
    payoffs = []
    for lost in combinations(s, 2):
        survivors = [i for i in s if i not in lost]
        payoffs.append(max(price(tuple(sorted(survivors+[a, b]))) or 0 for a, b in combinations(h, 2)))
    return dict(achieved=payoffs, metric=min(initial, *payoffs))


if __name__ == "__main__":
    try:
        result = score()
    except (ValueError, TypeError, KeyError, OSError) as e:
        result = dict(reason=str(e), metric=-1)
    print(result["metric"] if "--metric" in sys.argv else json.dumps(result))
