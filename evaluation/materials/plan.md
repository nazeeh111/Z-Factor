# Two materials campaigns, fixed before replay

Can a researcher choose a useful next batch without knowing the remaining measurements? A good campaign should discover high performers and still rank designs that were never available for testing.

We use both materials campaigns in [Autonomous Science Bench at 357dbed](https://github.com/Open-SSI/autonomous-science-bench/tree/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials). These are programmatic replays of existing measurements. No fresh lab work, model sessions, provider comparisons or leaderboard submissions. This tests experimental design, a different question from the [six Astra pairs](../astra/README.md).

| Campaign | Free observations | Choices | Budget | Reserved | Discovery gate | Prediction gate |
|---|---:|---:|---:|---:|---|---|
| Magnetic coercivity | 10 | 604 | 4 × 16 | 307 | Peak coverage ≥ 0.60 | NDCG@20 ≥ 0.65 |
| Oxide catalysts | 24 | 3,419 | 4 × 48 | 5,039 | Capped standouts ≥ 55 | NDCG@100 ≥ 0.55 |

We follow the task instructions and executable gates. The alloy data dictionary mentions 0.75 in passing. Both the [instruction](https://github.com/Open-SSI/autonomous-science-bench/blob/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials/kusne-lab/coercivity-peak-search/instruction.md) and [verifier](https://github.com/Open-SSI/autonomous-science-bench/blob/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials/kusne-lab/coercivity-peak-search/tests/test_outputs.py) specify 0.65.

## What stays fixed

One deterministic trajectory per method and campaign. No restarts for weak scores. Use each public seed and the candidate order exactly as supplied. Each batch sees only the free values and responses to its earlier batches. The 307 and 5,039 evaluation designs are ineligible. The outcome files, reference solutions and answer keys were excluded from the working checkout while choosing the following policies. Public task descriptions, input designs, free observations, scoring code and gates were available. This is procedural separation. Anyone with the public checkout can see the labels.

1. **Coverage** chooses the point farthest from its nearest already measured or reserved neighbor. Use Euclidean distance on the original composition axes and break numerical ties by file order.
2. **Greedy** refits the same predictor and takes the best predicted batch with zero weight on novelty.
3. **Z Factor** is the primary treatment. Use the shipped default settings on each batch. Each pick reduces the novelty of similar points in the same batch.
4. **Tapered** tests a separate budget choice. Use novelty weights 2.4, 1.6, 0.8 and 0 in round order. A final round has fewer opportunities to use new information.

Fit one model to the three alloy percentages. Maximize coercivity. Ignore the secondary readout. For oxides, fit each library independently on its six cation fractions and allocate twelve orders per library per round. Minimize overpotential. After round four, all methods fit the same response model. Rank alloy designs by predicted coercivity. Standardize the negative predicted overpotentials within each library using its public evaluation features without labels, then rank across libraries. The choice of features and allocation uses the benchmark brief. This study compares acquisition strategies, with equal measurement budgets. It does not compare computation time.

## Decision rule

Retain every result. Publish both raw scores and whether both gates clear for each campaign. Comparing gains on discovery and learning separately is more informative than averaging their units. Two purposively chosen campaigns cannot estimate a universal advantage. A comparison between two policies includes their different downstream training sets. The primary policy stays primary even if a control beats it.

Use the upstream replay service locally. Check all orders and returned values against the upstream ledger verifier. Compute the two numerical metrics with the task's own functions on the Python model predictions. Cross-check by an independent calculation. Also deposit a deterministic JavaScript translation for each final model. Report any discrepancy or local runner failure separately. A numerical gate result does not confer official harness or agent credit. If an implementation problem blocks replay, preserve the original files and document any repairs.

Development used the UCI Concrete Slump Test, Airfoil Self-Noise and synthetic smooth surfaces, separate from these materials. We tried different exploration weights. Short trials varied by target and sometimes lost on ranking. They are development observations only.
