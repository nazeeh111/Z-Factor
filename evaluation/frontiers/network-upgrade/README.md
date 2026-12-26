# Adding one node costs at least eight old links

**Computer-assisted result for one specified network.** Start with the [41-node graph](../limits/engineering/ports.txt) and its 82 links. If there is a 42-node simple undirected graph with maximum degree four and diameter at most three, at most **74** of these links can survive under any injection of the original nodes. The statement is conditional on the reductions and programs below. The existence of a qualifying 42-node graph remains open. No claim of priority or attainability at eight losses is made.

## What changed

The [archived investigation](../limits/results/engineering/paper-19/report.md) excluded up to six losses. We ran two existing programs on the next layer. This is a post-trial extension. It changes no benchmark score.

| Exactly seven links removed | [Symmetry reduction](../limits/results/engineering/paper-19/evidence/loss.cpp) | [Direct enumeration](../limits/results/engineering/paper-20/evidence/upgrade.cpp) |
|---|---:|---:|
| Deletion sets examined | 1,900,910,860 | 3,801,756,816 |
| Deletion sets covered | 3,801,756,816 | 3,801,756,816 |
| Surviving the first filter | 6,698,702 | 13,394,365 |
| Calls to complete a graph | 55,976,097 | 27,483,005 |
| Fully assigned leaves visited | 144 | 0 |
| Qualifying completions | 0 | 0 |

The programs use different case orders, pruning and symmetry handling. They share the graph model and some necessary distance tests. Calls and leaves count visits, which can repeat a graph. The [full counters](counts.txt) include every layer from two through seven.

## Why the search covers arbitrary relabeling

Pick any injection and label the image of each old vertex by its old name. Call the extra vertex 41. This turns the retention question into a labeled edge comparison without fixing the topology of the new graph.

A vertex of degree at most three could reach at most 1 + 3 + 9 + 27 = 40 vertices in three hops, itself included. All 42 vertices must therefore have degree four. The new graph has 84 edges. Losing exactly *k* of the 82 old edges leaves *k* + 2 new ones to place. Four touch vertex 41. This immediately excludes zero and one loss.

For each deletion set, both programs forbid adding back a deleted edge. Such a graph belongs to a smaller deletion set. All new edges have to join vertices with free ports. A saturated pair still more than three steps apart can only be repaired by a new middle link between two neighbors. The first program branches over those possibilities. The second also measures how far each vertex is from a free port and rejects impossible paths before branching. The proofs of the early rejection rules are in [the first derivation](../limits/results/engineering/paper-19/report.md) and [the second derivation](../limits/results/engineering/paper-20/report.md).

The first program checks and uses a graph automorphism of order two. Its invariant deletion sets consist of fixed edges and complete pairs of exchanged edges. The replay separately counts these sets and checks that the number of representatives equals half the sum of the total and invariant counts. The second program traverses every deletion set without taking this quotient.

## Replay

Use Python 3.11+ and a C++17 compiler available as `c++` with GCC or Clang builtins. No network or language model is needed. From a full checkout or the release kit, run

```sh
python3 -IBS evaluation/frontiers/network-upgrade/replay.py --controls
python3 -IBS evaluation/frontiers/network-upgrade/audit.py
python3 -IBS evaluation/frontiers/network-upgrade/replay.py
```

The short controls give each program a 13-vertex graph with steps ±1 and ±4 modulo 13. Both must produce a 14-vertex graph losing exactly seven links. Python checks the returned graphs for degree, distance and retention. Only the controls adapt instance constants, symmetry and the starting layer. They catch a solver that rejects everything.

The [small-instance audit](audit.py) tests for selective false negatives. Start on 19 vertices with the same steps modulo 19. For every three-link deletion, try every choice of four distinct neighbors of the new node. The two remaining free ports force the last link. Check the final graph directly with no distance pruning. This reference found **7,068 feasible sets among 8,436**. Both adapted programs returned exactly that set, with zero disagreements. The audit disables the symmetry shortcut to compare labeled instances. Agreement on a smaller graph cannot prove coverage at 42.

The full command compiles the **unmodified archived sources** and compares every row with the saved counters. Allow time for two exhaustive searches. The local development runs also wrote intermediate counts after finishing each pair of initial edge choices so an interruption could be recovered. The replay needs no intermediate files.

[Inspect the original graph and a failed edit](../../../examples/networks/README.md) · [Separate upper bound on network size](../network48/README.md)
