"""Rebuild the expected answers and report paired differences for each block."""
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import summary
from scoring import unique


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) == 2 else HERE/"timings.jsonl"
    data = [json.loads(line, object_pairs_hook=unique) for line in source.read_bytes().splitlines()]
    summary(data)
    print("Other policy minus selective, four paired differences followed by their median")
    for n in (1, 4):
        groups = {(r["arm"], r["block"]): r for r in data[3:] if len(r["changed"]) == n}
        for method in ("direct", "cache", "all"):
            for kind in ("cpu", "wall"):
                gap = [groups[method, i][kind]-groups["select", i][kind] for i in range(1, 5)]
                print(n, method, kind, *(f"{v:.4f}" for v in [*gap, median(gap)]))
