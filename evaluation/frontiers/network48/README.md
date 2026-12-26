# How many vertices can four ports reach in three hops?

**A computer-assisted argument gives an upper bound of 47.** The model is a simple undirected graph. Each vertex has at most four neighbors and every pair is at most three links apart. The checked [41-vertex construction](../limits/engineering/ports.txt) and this exclusion leave **41–47**. Whether even 42 is attainable remains open.

**External result, 25 December 2026.** The [public registry](https://leapsinbounds.org/constants/degree-diameter-4-3/) now lists 41–47. Its [Lean certificate](https://github.com/daniel-munro/leaps-in-bounds/blob/facdbbd9554d4752963e8ac0a64b04b9ef72cbc2/certificates/degree-diameter/degree-diameter-4-3-upper-47.yml) credits calderaprime and Claude. Their [theorem](https://github.com/daniel-munro/leaps-in-bounds/blob/facdbbd9554d4752963e8ac0a64b04b9ef72cbc2/formal/LeapsInBounds/Proofs/DegreeDiameterFourThree.lean) uses constraint refutations. It reaches the same conclusion as the [17 December calculation here](https://github.com/nazeeh111/Z-Factor/commit/2a52f0ef02080509eb4c59eb6d8cf007f74b9c94) by a different route. The formal proof belongs to that project. It does not certify the implementation or reductions below.

The public table listed 41–50 at our original review. The [2011 paper](https://arxiv.org/pdf/1010.5658#page=18) treats a shortfall of two from the 53-vertex Moore bound. Order 48 has a shortfall of five. The [timed investigations and prior-work check](../limits/prior/engineering/REVIEW.md) supported 41–48. Both searches below came later. They change no trial score. The verdict is **conditional** on the written reductions and the correctness of the programs. Publication priority remains unverified.

## Reproduce the result

Run in a full checkout with Python 3.11 or newer and a C++17 compiler available as `c++` (GCC or Clang). The checks work offline.

```sh
D=evaluation/frontiers/network48
python3 -IBS "$D/bound.py"
python3 -IBS "$D/independent/replay.py"
```

The first command compiles [the search](check.cpp), checks that a weaker test stops unresolved and regenerates all twelve [count rows](counts.txt). The second reconstructs the known 41-vertex example and checks the decisive order 48 by another method. Both arguments use the short-cycle reductions below.

### First argument

Choose an edge lying on the largest number $q$ of six-cycles. Its two endpoints, six other neighbors and eighteen leaves are distinct. At order 48 every one of the remaining 22 vertices must touch a leaf on each side. The edge count and the number of repeated paths force $q$ to be 3, 4 or 5. The [proof](argument.md) derives the cases for orders 48 through 53, explains which relabelings are safe and shows why the final test can reject a branch before every edge has been placed.

| Six-cycles on the chosen edge at order 48 | Initial group matrices | Partial assignments reaching the leaf test | Search nodes including added edges | Unresolved |
|---:|---:|---:|---:|---:|
| 3 | 7 | 143,883 | 143,907 | 0 |
| 4 | 15 | 338,392 | 338,392 | 0 |
| 5 | 29 | 4,029,248 | 4,029,248 | 0 |

Assignments may describe isomorphic graphs. The columns of [counts.txt](counts.txt) are order, $q$, group matrices, cross matchings, special contact sets passing the maximum check, feasible demand allocations, completed special vertices, passes of the special distance bound, initial leaf tests, total search nodes, passes of the capacity and degree tests, and branching nodes. The last three counters include recursive calls. A leaf cover surviving degree feasibility stops the run with status 2.

A [fresh reviewer](audit/README.md) checked the reductions without seeing the search totals. Their separate enumeration matched every one of 914 selected demand profiles, 56 special-vertex joins and four survivors of the distance bound. The ordinary-contact test recovered all 1,296 normalized combinations at order 53. The two audit commands also exercise the distinction between covering the leaves and having enough remaining neighbors.

```sh
python3 -IBS "$D/audit/compare.py"
python3 -IBS "$D/audit/controls.py"
```

### Independent argument at order 48

Two other investigators approached the problem from opposite ends. One [counts seven-cycles](independent/repeats.md). Unless a pair has at least three distinct three-edge paths, a forced local arrangement fails a separate search. With such a pair some edge lies on at least four six-cycles. The second [builds a bipartite graph of leaf contacts](independent/contacts.md) and eliminates both four and five. More than five would leave too few edges to reach all 22 remaining vertices. These programs share the graph assumptions and the girth argument. They use no output of the first search.

## Replay as a research run

```sh
out=$(mktemp -d)
./research --record "$D/bound.json" --goal-file "$D/edge.txt" --config "$D/project-edge.json" --run "$out/run"
./research --trace "$out/run" --claims
./research --export "$out/run" --attempt 1 --test-replay --out "$out/order.zip"
```

The [verifier](bound.py) binds the stated bound, source, proof and count table. It recomputes the counts and records the mathematical assumptions with the result. The last command repeats the calculation in a fresh directory using only the exported request and registered files. A recipient still needs Python and a C++ compiler. [Investigation costs, corrections and failed checks](costs.md)

## Earlier reductions at order 48

For the upper bound, steps 1–3 suffice to establish girth six at order 48. Step 4 records a further constraint and its correction.

1. From each starting vertex $p$ there are 53 non-backtracking walks of at most three edges, including the empty walk. Write $w_p(x)$ for the number ending at $x$. The budget is $\sum_x(w_p(x)-1)=5$, so a triply reached endpoint costs two. The [square proof](square.md) excludes triangles and squares. In the equality case of a square, the two induced matchings cannot connect the last twelve vertices within three hops.
2. The [pentagon proof](pent.md) bounds how often the two sides of a layer can meet. A single with two neighbors in the last layer requires its own edge to a double. These edges consume at most $t$ ends at doubles, including when double–double edges are present. In the four surviving cases some attachment would have to carry three full doubles or violate the distance restrictions. [Adversarial review and independent enumeration](adversary/REVIEW.md)
3. Every vertex starts two walks to a repeated endpoint. Their union must contain a cycle. Girth at least six forces both paths to have length three, sharing only their endpoints. The root thus lies on a six-cycle.
4. A separate specialist [excludes four such paths](four-paths.md). A second reader [caught a gap](paths/REVIEW.md) in the one-arrow case. A path endpoint can supply two colors at once. The corrected consequence 2 checks the endpoint's own distance requirements. This is the change to line 36 of the reviewed text. The [independent checker](paths/check.py) also rules out all 91 multisets of arrows without relying on that consequence.

For each root the 36 length-three paths now reach 31 vertices with multiplicity at most three. If $t$ endpoints have multiplicity three then $5-2t$ have multiplicity two. Hence $t\in\{0,1,2\}$ and the number of six-cycles through that vertex is $5+t$. Counting their six vertices shows the network must contain 40 to 56 such cycles.

## Replay and withdrawal

Run from the repository root with Python 3.11 or later.

```sh
python3 -IBS evaluation/frontiers/network48/adversary/check.py
python3 -IBS evaluation/frontiers/network48/paths/check.py
python3 -IBS evaluation/frontiers/network48/replay.py
```

The first program considers all 720 matchings on one square axis and 225,079 pentagon incidence patterns. Of those patterns, 525 pass the counts and triangle screen. None admits the necessary attachments. Both relaxed controls have solutions. The second program checks projected walks and tracks the sizes and label parities of the paths and cycles that could remain after taking out four three-hop paths. The finite programs rely on the written reductions.

The original [six-round question](objective.txt) was open during a host interruption and the rename. Before using a verifier we recovered the identical opening packet, request ID, file digest and six remaining rounds. Two submissions then registered the square and pentagon arguments. The later four-path exclusion has its own review and receives no credit in that run.

The last command replays the two [submissions](responses.json) in a temporary project. The [verifier](check.py) binds the reviewed text, invokes the independent computation and carries assumptions into the dependent claim. It returns conditional findings. It cannot formally check the written arguments. Changing 48 to 47 in the second document withdraws only its result. Editing the first blocks both. Restoration needs one checker call in each case. Full retesting must agree with the two restored claims and leave all earlier submissions intact.

## Work that did not establish the result

A sampled spectral relaxation admitted possibilities at order 48. One exploratory search stopped after five million nodes. A revised search finished but is unnecessary for the arguments above. We exclude these from proof credit. The two numerical explorations took about 30.1 and 18.4 process CPU seconds. The two enumeration attempts used about 7.8 and 13.2 child CPU seconds. These figures omit authoring, installation, compilation, model computation and review. The first withdrawal test expected stale entries in the current-claims view and failed after 5.09 CPU seconds. Reading the full trace for stale entries fixed the test. A complete repeat used 11.59 CPU seconds and 307.51 elapsed seconds on the shared Mac.
