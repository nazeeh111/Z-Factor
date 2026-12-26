"""Replay two networks offline. Keep the open investigation with --run DIR."""
import argparse
from contextlib import redirect_stdout
import io
from itertools import combinations
import json
from pathlib import Path
import tempfile

import xfactor

HERE = Path(__file__).resolve().parent


def missed_pairs(edges):
    """Count unreachable pairs after three simultaneous neighborhood expansions."""
    neighbors = [[] for _ in range(42)]
    for u, v in edges:
        neighbors[u].append(v)
        neighbors[v].append(u)
    # Each vertex holds a bit set of the vertices it can currently reach.
    seen = [1 << v for v in range(42)]
    for _ in range(3):
        seen = [near | seen[a] | seen[b] | seen[c] | seen[d]
                for near, (a, b, c, d) in zip(seen, neighbors)]
    return sum(42 - near.bit_count() for near in seen) // 2


def original():
    return [list(map(int, line.split())) for line in (HERE / "open/ports.txt").read_text().splitlines()]


def insertions(edges):
    """Exhaust two-link insertions. The checker uses a separate shortest-path algorithm."""
    for i, j in combinations(range(len(edges)), 2):
        a, b = edges[i], edges[j]
        if set(a).isdisjoint(b):
            trial = [e for e in edges if e != a and e != b] + [[v, 41] for v in a + b]
            yield missed_pairs(trial), i, j, trial


def candidates(case):
    if case == "solved":
        yield "Count possible shortest paths", "At most 10 nodes", {"moore": 10}
        # Petersen graph. Each pair of symbols connects to the three disjoint pairs.
        pairs = list(combinations(range(5), 2))
        edges = [[i, j] for i, j in combinations(range(10), 2) if set(pairs[i]).isdisjoint(pairs[j])]
        yield "Join disjoint pairs", "Ten nodes attain the bound", dict(nodes=10, edges=edges)
    else:
        yield "Count possible shortest paths", "At most 53 nodes", {"moore": 53}
        edges = original()
        yield "Replay the public construction", "41 nodes work", dict(nodes=41, edges=edges)
        best = None
        for count, (misses, _, _, trial) in enumerate(insertions(edges), 1):
            if best is None or misses < best[0]:
                best = misses, trial
        misses, trial = best
        yield (f"Search all {count:,} two-link insertions", f"The closest design misses {misses} pairs",
               dict(nodes=42, edges=trial))


def command(*args):
    # Use the same request, checkpoint and verifier path as an external agent.
    with redirect_stdout(io.StringIO()) as stream:
        xfactor.main(list(map(str, args)))
    return json.loads(stream.getvalue())


def play(case, run, reply):
    job = HERE / case
    command("start", "--native", "--config", job / "project.json", "--goal-file", job / "objective.txt",
            "--run", run, "--knowledge", "isolated")
    packet = command("next", run)
    for strategy, claim, certificate in candidates(case):
        reply.write_text(json.dumps(dict(request_id=packet["request_id"], strategy=strategy,
                                         claim=claim, certificate=certificate)), encoding="utf-8")
        packet = command("submit", "--next", "--", run, reply)
        check = packet["latest"] if "latest" in packet else packet["previous"][-1]["check"]
        print(f"  {strategy}\n    {check['detail']}", flush=True)
    return packet


def main(argv, launcher, shell_argument):
    parser = argparse.ArgumentParser(prog=launcher + " --demo networks", description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--run", type=Path, help="New directory for the open case. Default runs are temporary.")
    mode.add_argument("--html", action="store_true", help="Print an offline inspector for the 3,075 two-link edits")
    args = parser.parse_args(argv)
    if args.html:
        edges = original()
        edits = sorted(([i, j, bad] for bad, i, j, _ in insertions(edges)), key=lambda row: row[2])
        data = json.dumps(dict(edges=edges, edits=edits), separators=(",", ":"))
        page = (HERE / "inspect.html").read_text(encoding="utf-8")
        print(page.replace("<!-- network data -->", data))
        return
    if args.run and (args.run.exists() or args.run.is_symlink()):
        parser.error("Choose a new directory. Inspect a saved investigation with --progress DIR.")
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        reply = tmp / "reply.json"
        print("Z-Factor   /   How many nodes can a network connect?\n")
        print("Three links per node, two hops", flush=True)
        solved = play("solved", tmp / "solved", reply)
        if solved.get("status") != "verified" or solved["checked_progress"]["bounds"]["state"] != "meet":
            raise ValueError("Could not reproduce the ten-node optimum.")
        print("\nFour links per node, three hops", flush=True)
        run = args.run or tmp / "open"
        if args.run:
            run.mkdir(parents=True)
        packet = play("open", run, reply)
        bounds = packet["checked_progress"]["bounds"]
        if bounds["state"] != "open" or packet["previous"][-1]["check"]["status"] != "unresolved":
            raise ValueError("The open case changed. Inspect the checker results before continuing.")
        print(f"  Still open. This replay alone bounds the answer between {bounds['lower']['value']} "
              f"and {bounds['upper']['value']}.")
        print("\nPrior work to inspect separately")
        print("  The public range is 41 to 47. The upper bound has a separate Lean proof.")
        print("  Separate searches rule out losing seven or fewer links from this graph.")
        guide = HERE / "README.md"
        if guide.is_relative_to(Path.cwd()):
            guide = guide.relative_to(Path.cwd())
        print(f"  Read {shell_argument(str(guide))} before searching for an upgrade.")
        if args.run:
            path = shell_argument(str(run.resolve()))
            print(f"\n  {launcher} --handoff {path}\n  {launcher} --resume {path}")
        else:
            print(f"\nKeep the open case with {launcher} --demo networks --run research-runs/network")
