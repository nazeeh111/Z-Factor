# A solved case and an open problem

How many nodes can a simple undirected network connect when every node has a port limit and every pair has a hop limit? This is the **degree–diameter problem**. A graph that works gives a lower bound. An argument ruling out larger graphs gives an upper bound.

Run the [offline search](replay.py) from the repository root or extracted kit. No model, external data or compiler is needed. Omit `--run` to discard both runs on exit.

```sh
./research --demo networks --run research-runs/network
./research --handoff research-runs/network
```

## Three ports, two hops

From one node you can visit at most three neighbors, then at most two new nodes from each. This gives **1 + 3 + 6 = 10** nodes at most. To attain it, label the nodes by the ten unordered pairs of five symbols. Join disjoint pairs. Every pair of nodes that shares a symbol has a common neighbor made of the two unused symbols. This is the Petersen graph.

The [checker](check.py) computes the counting bound, verifies all 15 links and checks all 45 distances. The graph meets the bound. That joint check resolves the [original question](solved/objective.txt).

## Four ports, three hops

The same path count gives **1 + 4 + 12 + 36 = 53**. The [public construction](open/ports.txt) has 41 nodes. Checking its 82 links recovers 82 pairs one hop apart, 243 two hops apart and 495 three hops apart. The **41–53** interval in your run reflects only what this short checker computed.

To insert a node by removing only two links, choose two that share no endpoint. All four freed ports must connect to the new node. There are 82 × 81 / 2 pairs of links, of which 41 × 6 share an endpoint. That leaves **3,075** possibilities.

The demo tries them all. It propagates sets of reachable nodes for three rounds and counts how many unordered pairs still cannot connect. A unique design minimizes the misses. Remove links (6, 12) and (16, 20). Connect their four endpoints to a new node labeled 41. A separate breadth-first search confirms that the resulting graph passes 855 of 861 distance tests. This reproduces an [archived calculation](../../evaluation/frontiers/limits/results/engineering/paper-19/report.md).

<picture><source media="(max-width: 600px)" srcset="../../docs/media/network-small.svg"><img width="960" src="../../docs/media/network.svg" alt="In the shortest-path tree rooted at the new node, nodes 0 and 26 lie beyond the three-hop limit."></picture>

The six failing pairs are (0, 41), (10, 12), (10, 20), (12, 14), (20, 30) and (26, 41). The figure shows one shortest path to each node from 41. The other four failures are between old nodes. [Independent all-pairs calculation](../../tests/test_networks.py)

## Inspect a graph in your browser

```sh
./research --demo networks --html > network-lab.html
./research --progress research-runs/network --attempt 3 > attempt.json
```

Open `network-lab.html` locally. Choose two links to remove or open `attempt.json`. Each cell shows a shortest distance, with the same pair on either side of the diagonal. Choose a failed pair to see one shortest path. The lab recomputes distances in JavaScript and checks the selected edit against the Python search. Rank is one plus the number of edits with fewer failures.

You can also open a JSON graph such as `{"nodes":3,"edges":[[0,1],[1,2]]}`. Labels start at zero. The inspector accepts simple graphs on 1 to 53 nodes with up to four links per node. It saves just the nodes and edges. Use the Python verifier on the original file for research claims. The browser is for inspection and uses JavaScript number and JSON parsing rules.

## Where to start a real search

Read these sources before treating a result as new. The local checker does not establish their stronger exclusions.

| Evidence | What it supports |
|---|---|
| [Leaps in Bounds](https://leapsinbounds.org/constants/degree-diameter-4-3/) and [the construction](https://github.com/daniel-munro/leaps-in-bounds/blob/main/certificates/degree-diameter/degree-diameter-4-3-lower-41.s6) | A public range of **41–47** when checked on 26 December 2026. [Comellas’s catalogue](https://web.mat.upc.edu/francesc.comellas/delta-d/desc_g/desc_g3.html) credits Allwright with 41-node graphs in 1992. |
| [Feria-Purón, Miller and Pineda-Villavicencio](https://arxiv.org/abs/1010.5658) | Theorem 6.1 excludes order 51. The larger two orders were already excluded. |
| [Separate Lean certificate](https://github.com/daniel-munro/leaps-in-bounds/blob/facdbbd9554d4752963e8ac0a64b04b9ef72cbc2/certificates/degree-diameter/degree-diameter-4-3-upper-47.yml) | The registry credits calderaprime and Claude. Its [theorem](https://github.com/daniel-munro/leaps-in-bounds/blob/facdbbd9554d4752963e8ac0a64b04b9ef72cbc2/formal/LeapsInBounds/Proofs/DegreeDiameterFourThree.lean) excludes orders 48 through 53 using formal refutations built from graph constraints. |
| [Two computer-assisted arguments](../../evaluation/frontiers/network48/README.md) | The repository gives a conditional **41–47** range. The upper endpoint depends on the written reductions and search implementations. Priority is unverified. |
| [Earlier edit search](../../evaluation/frontiers/limits/results/engineering/paper-19/report.md) | No qualifying upgrade to 42 can lose six or fewer old links from this specific graph, even after relabeling. This restriction leaves other starting graphs available. |
| [Seven-link exclusion](../../evaluation/frontiers/network-upgrade/README.md) | Both archived programs also exclude the next layer. Any successful upgrade must lose at least eight original links. This conclusion depends on the search reductions and implementations. |

A 42-node graph must be 4-regular. A node with just three neighbors could reach at most 1 + 3 + 9 + 27 = 40 nodes including itself. Try a different starting graph or a construction that enforces regularity by design. A symmetry restriction can simplify search, but it may exclude the very graph you want.

## Continue or challenge the result

```sh
./research --progress research-runs/network --attempt 2
./research --progress research-runs/network --attempt 3
./research --resume research-runs/network
```

The two receipts contain the working graph and the near miss. The final command gives your agent the outstanding request. Submit a new certificate with `nodes` and `edges` using integer labels from 0 through `nodes - 1`. The checker tests loops, duplicate links, degrees, connectivity and all distances. A larger feasible graph that falls below the elementary counting bound still receives `partial`. Any sharper impossibility argument needs a checker covering that argument.

For a fresh investigation use `./research --native --problem examples/networks/open --run research-runs/fresh`. [Make your own problem folder](../../docs/problems.md)
