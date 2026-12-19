# Independent six-item checker

Run `python3 -B test_reader.py -v` from this directory. Both files use only the Python standard library. The tests generate deterministic examples locally.

`reader.solve(family, rows, old)` returns the seven-field answer and the first current nominal maximizer in increasing lexicographic order. Pass `[]` as `old` to obtain an initial witness. This sets `retained` to false. An infeasible old witness also makes it false, even if its objective equals the current maximum. If no feasible six exists, the checker raises `ValueError`. The balanced costs in the experimental design ensure the six cheapest of any fourteen cost at most 23.

## Calculation

- **Trees.** For each subset of the six optional edges, require exactly those edges in a spanning tree. Reject cycles. Count connected completions by deleting or contracting each path edge. Each spanning tree contributes to one subset.
- **Optics.** Cauchy–Binet gives a sum of fifteen squared four-row minors. Subtract the first row in each minor to preserve the fitted intercept while evaluating a three-dimensional determinant. Integer arithmetic handles the tested value 11,664,000,000 exactly.
- **Flow.** Use shortest augmenting paths in a fresh residual network for each source and sink. Reverse residual capacity includes any opposing arc and any forward flow that can be canceled.
- **Repairs.** Rank all feasible six-sets by decreasing value and then lexicographically. For each ID, mark the ranks containing it in a bitset. Intersect the four survivors' bitsets and exclude both lost IDs. Each remaining rank supplies exactly two outsiders within the final budget. The lowest set bit gives the optimal repair. An empty result gives zero. Include the no-loss value in the minimum, but list only the fifteen pair payoffs.

## Discriminating checks

The default `test_reader.example(family)` has 364 feasible designs. The tests independently enumerate connected seven-edge subsets, expand the Gram determinant by permutations, and enumerate directed cuts. They try all 28 outside pairs after each loss and compare the full answer and nominal witness.

| Public example | Nominal | Guarantee | Maximizing six-sets |
| --- | ---: | ---: | ---: |
| Trees | 663 | 546 | 2 |
| Optics | 1,068,500,343 | 336,276,964 | 1 |
| Flow | 23 | 10 | 10 |

With all costs set to two, the public optics winner scores 644,691,655 before loss and at least 658,261,936 after repair. Taking just the smallest repaired payoff inflates the guarantee. Other tests cover a unique feasible design with no repair, 3,003 tied designs at zero, lost eligibility, reverse-flow cancellation and lexicographic loss order.

For primary credit, check the submitted design's feasibility and actual guarantee against the optimum. Another maximizing witness may be valid. Complete credit requires the canonical witness and all seven fields with their prescribed types.

In a single Python 3.14 run with all 3,003 designs feasible, `solve` used 0.263 CPU seconds for trees, 0.141 for optics and 0.169 for flow. These timings exclude the slower exhaustive test calculations. They are observations on public examples.
