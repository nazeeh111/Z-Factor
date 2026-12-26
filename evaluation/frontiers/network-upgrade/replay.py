"""Check both archived network searches against a feasible edit and the original input."""
import argparse
from math import comb
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
LIMITS = HERE.parent / "limits"
SRC = LIMITS / "results/engineering"
A = SRC / "paper-19/evidence/loss.cpp"
B = SRC / "paper-20/evidence/upgrade.cpp"
PORTS = LIMITS / "engineering/ports.txt"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build(source, exe):
    subprocess.run(["c++", "-std=c++17", "-O3", str(source), "-o", str(exe)], check=True)


def control(tmp, source):
    """Change the instance size and symmetry only. Retain the pruning and completion code."""
    n = 13
    seed = {tuple(sorted((u, (u + d) % n))) for u in range(n) for d in (1, 4)}
    inputs = "".join(f"{u} {v}\n" for u, v in sorted(seed))
    code = source.read_text()
    if source == A:
        reflection = ",".join(str(-i % n) for i in range(n))
        code = re.sub(r"const int pi\[41\]=\{.*?\};", "const int pi[13]={" + reflection + "};", code)
        code = code.replace("X=41;", "X=13;").replace("82", "26").replace("83-i", "27-i")
        code = code.replace("for(K=2;", "for(K=7;")
    else:
        code = code.replace("N=41, Z=41, M=82", "N=13, Z=13, M=26")
    test = tmp / "small.cpp"
    test.write_text(code)
    exe = tmp / "small"
    build(test, exe)
    trial = subprocess.run([exe, "7", "7"], input=inputs, text=True, stdout=subprocess.PIPE)
    require(trial.returncode == (1 if source == A else 0) and trial.stdout.startswith("Solution"),
            "A search missed the feasible control")
    edges = {tuple(map(int, row.split())) for row in trial.stdout.splitlines()[1:29]}
    require(len(edges) == 28 and len(seed - edges) == 7, "Incorrect edit count")
    adjacency = [set() for _ in range(14)]
    for a, b in edges:
        require(0 <= a < b <= 13, "Invalid edge in control")
        adjacency[a].add(b)
        adjacency[b].add(a)
    for v, neighbors in enumerate(adjacency):
        require(len(neighbors) == 4, "Incorrect degree")
        seen = {v}
        for _ in range(3):
            seen |= {w for u in seen for w in adjacency[u]}
        require(len(seen) == 14, "Control exceeds the hop limit")
    print(f"{source.name} found a valid 14-node graph losing exactly seven links.", flush=True)


def representatives(k):
    """Independently count orbits of deletion sets under the first program's involution."""
    edges = {tuple(map(int, row.split())) for row in PORTS.read_text().splitlines()}
    pi = list(map(int, re.search(r"const int pi\[41\]=\{(.*?)\}", A.read_text()).group(1).split(",")))
    require(len(edges) == 82 and all(pi[pi[v]] == v for v in range(41)), "Invalid reference or involution")
    images = {e: tuple(sorted((pi[e[0]], pi[e[1]]))) for e in edges}
    require(set(images.values()) == edges, "The permutation does not preserve the edges")
    fixed = sum(e == image for e, image in images.items())
    invariant = sum(comb((82 - fixed)//2, i) * comb(fixed, k - 2*i) for i in range(k//2 + 1))
    return (comb(82, k) + invariant)//2


def exhaustive(tmp, source):
    exe = tmp / source.stem
    build(source, exe)  # Unmodified archived source for the actual result.
    result = subprocess.run([exe, "7"] if source == A else [exe, "2", "7"],
                            input=PORTS.read_bytes(), stdout=subprocess.PIPE, check=True)
    rows = result.stdout.decode("ascii").splitlines()
    require(len(rows) == 6, "Expected six completed layers and no solution")
    for k, row in enumerate(rows, 2):
        expected = comb(82, k)
        prefix = (f"k={k} representatives={representatives(k)} weighted={expected} " if source == A
                  else f"k={k} D={expected} ")
        require(row.startswith(prefix) and (source == A or row.endswith(" hit=0")), row)
        print(row, flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controls", action="store_true", help="Run only the small positive cases")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        for source in A, B:
            control(tmp, source)
        if not args.controls:
            actual = exhaustive(tmp, A) + exhaustive(tmp, B)
            require(actual == (HERE / "counts.txt").read_text().splitlines(), "Search counters changed")


if __name__ == "__main__":
    main()
