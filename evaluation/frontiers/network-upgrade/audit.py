"""Compare every feasible three-loss set on a smaller graph with unfiltered completion."""
from itertools import combinations
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay import A, B, build, require

N = 19
EDGES = sorted({tuple(sorted((v, (v + step) % N))) for v in range(N) for step in (1, 4)})


def qualifies(edges):
    graph = [set() for _ in range(N + 1)]
    for a, b in edges:
        graph[a].add(b)
        graph[b].add(a)
    for v in range(N + 1):
        if len(graph[v]) != 4:
            return False
        seen = {v}
        for _ in range(3):
            seen |= set().union(*(graph[x] for x in seen))
        if len(seen) != N + 1:
            return False
    return True


def reference():
    """No distance pruning. Four deficits meet N, the remaining two meet each other."""
    original = set(EDGES)
    for ids in combinations(range(len(EDGES)), 3):
        removed = {EDGES[i] for i in ids}
        stubs = sorted(x for edge in removed for x in edge)
        for neighbors in combinations(set(stubs), 4):
            ends = stubs.copy()
            for x in neighbors:
                ends.remove(x)
            a, b = ends
            if a == b or (a, b) in original:
                continue
            proposed = (original - removed) | {(x, N) for x in neighbors} | {(a, b)}
            if qualifies(proposed):
                yield ids
                break


def filtered(tmp, source):
    """Keep the search rules. Adapt dimensions and continue after a successful deletion set."""
    code = source.read_text()
    record = 'printf("FOUND %d %d %d\\n", chosen[0], chosen[1], chosen[2]);'
    if source == A:
        # Identity makes edge IDs match the input order and disables the symmetry shortcut.
        permutation = ",".join(map(str, range(N)))
        code = re.sub(r"const int pi\[41\]=\{.*?\};", "const int pi[19]={" + permutation + "};", code)
        code = code.replace("X=41;", "X=19;").replace("82", "38").replace("83-i", "39-i")
        code = code.replace("for(K=2;", "for(K=3;")
        code = re.sub(r"void solution\(\)\{.*?\n\}", "void solution(){throw 1;}", code, flags=re.S)
        # A hit normally exits. Unwind the current completion and restore the seed.
        code = code.replace("complete(s|bit(X));", """try { complete(s|bit(X)); }
        catch (int) {
            """ + record + """
            for(int i=0;i<=X;i++){H[i]=G[i];missing[i]=0;}
            return;
        }""")
    else:
        code = code.replace("N=41, Z=41, M=82", "N=19, Z=19, M=38")
        code = code.replace("if(admissible(x,r,c,m) && test(x)) return true;",
                            "if(admissible(x,r,c,m) && test(x)) std::" + record)
    path = tmp / "test.cpp"
    path.write_text(code)
    build(path, tmp / "run")
    inputs = "".join(f"{a} {b}\n" for a, b in EDGES)
    rows = subprocess.check_output([tmp / "run", "3", "3"], input=inputs, text=True).splitlines()
    return {tuple(map(int, r.split()[1:])) for r in rows if r.startswith("FOUND ")}


if __name__ == "__main__":
    exact = set(reference())
    require(0 < len(exact) < 8436, "Expected both feasible and infeasible cases")
    print(f"Unfiltered completion found {len(exact)} feasible deletion sets out of 8436.", flush=True)
    with tempfile.TemporaryDirectory() as work:
        for program in A, B:
            observed = filtered(Path(work), program)
            print(program.name, len(observed), "feasible sets,", len(observed ^ exact), "disagreements", flush=True)
            require(observed == exact, "Coverage or search mismatch")
