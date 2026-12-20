# Why two failures can require seven standbys

This is a post-run calculation on the [public tree example with twelve edits](examples.jsonl). It was made separately from all timed assignments. No claim of publication priority is attached to this instance.

Start from the path on vertices 0 through 7 in order. Each eligible item adds one undirected edge. The [fourteen options](seven.py) are listed as (ID, endpoint, endpoint, cost). Select six at total cost at most 29. An adversary may remove any two of those six extra edges, or none. After observing a loss, keep the four survivors and replace both lost edges from a previously chosen reserve. Charge only the six edges then in use. Choose the best legal repair for each loss and take its spanning tree count, or zero if there is no repair. Maximize the worst count over the fifteen losses and the no-loss case.

The **maximum guarantee is 600**. Of 2,406 feasible original sets, only
`S = {0,1,2,3,8,13}` attains it. This set costs 27 and has 687 spanning
trees before failure.

**Seven standbys are necessary and sufficient.** The only minimum set is
`H = {4,6,10,12,15,16,17}`. Restricting the replacement pool cannot
improve a guarantee, so any design reaching 600 must use the unique
original set above. For each of the four losses below, just one of the
28 possible pairs from outside S reaches 600. The last column is the
best score among the other 27 pairs, with infeasible repairs scored zero.

| Lost IDs | Forced IDs | Trees | Best other score |
|---|---|---:|---:|
| 0,3 | 4,17 | 631 | 576 |
| 1,2 | 6,16 | 615 | 589 |
| 1,13 | 12,15 | 638 | 595 |
| 2,3 | 10,16 | 604 | 578 |

The four forced pairs together use all seven IDs in H. For sufficiency,
the repairs above and the following eleven repairs all respect the final
budget and use only H.

| Lost IDs | Added IDs | Trees |
|---|---|---:|
| 0,1 | 4,17 | 663 |
| 0,2 | 16,17 | 663 |
| 0,8 | 4,17 | 700 |
| 0,13 | 12,17 | 667 |
| 1,3 | 4,15 | 672 |
| 1,8 | 6,15 | 600 |
| 2,8 | 10,17 | 603 |
| 2,13 | 10,15 | 667 |
| 3,8 | 10,17 | 616 |
| 3,13 | 10,12 | 600 |
| 8,13 | 10,15 | 638 |

With **exactly three standbys**, the best guarantee is **591**, attained
by **13 pairs (S,H)** over seven distinct originals. For example,
`S = {1,2,3,4,10,13}` with `H = {5,8,17}` attains it. Sets are unordered
within each role. Different repair policies for one pair do not add to
the count.

## Reproduction and proof of coverage

Run `python3 -IBS evaluation/reanalysis/seven.py` from the repository root. The script uses the standard
library and integer arithmetic. It prints the original and standby
maximizers, including the complete list of 13 three-standby pairs.

1. Enumerate all 116,280 seven-edge subsets of the 21-edge graph. Track
   component labels while adding the seven edges. Reject a subset if an
   edge joins vertices already in one component. Each accepted subset
   merges eight components down to one, so it is a spanning tree. Record
   its exact extra-edge set A in a counter. For any S, summing the counts
   for A contained in S counts every spanning tree of the path plus S once.
2. Retain the six-ID sets of cost at most 29 in a lookup table. For each
   loss L, evaluate every pair P outside the original S by looking up the
   sorted union of the four survivors and P. A missing key contributes
   zero. Take the maximum over available pairs independently for each loss,
   then the minimum over the 15 losses and the unrepaired no-loss value.
3. Search originals in decreasing no-loss value. That value bounds both
   guarantees from above. The unrestricted guarantee also bounds the
   three-standby guarantee. The checker skips candidates only when a
   bound is strictly below the corresponding incumbent, preserving every
   tie. For the unrestricted winner, test standby sets by increasing size.

A separate check during review without pruning gave the same results over all
134,736 three-standby pairs. The [independent calculations](components/controls.py) also check the optimum using a Laplacian cofactor and path-edge contraction. The standalone checker reconstructs the reserve list and all thirteen maximizing pairs without importing either solver.
