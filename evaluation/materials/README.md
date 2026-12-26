# Choosing experiments under a fixed budget

**Can a batch policy find strong designs and still predict which unseen ones will work?** We replayed both materials campaigns in [Autonomous Science Bench](https://arxiv.org/abs/2610.18449) with the upstream lab and four deterministic policies. Each cell comes from **one** four-round trajectory. This compares how a planner spends its measurement budget. It uses existing experimental data, no language model and no new lab work.

[Pre-results plan](plan.md) · [Frozen code at 0c41909](https://github.com/nazeeh111/Z-Factor/tree/0c4190990612a84e28639d6a1ef19aefaa0ea5e7/evaluation/materials) · [All scores and order digests](results.json) · [Replay](#replay) · [Planner guide](../../docs/experiments.md)

## Results

A campaign requires **both** the discovery and held-out ranking thresholds. Higher is better. NDCG gives more weight to correctly identifying the highest-value designs near the top of the ranking.

| Policy | Alloy peaks | Alloy NDCG@20 | Oxide standouts, raw / credited | Oxide NDCG@100 | Both gates |
|---|---:|---:|---:|---:|---:|
| Required | 0.600 | 0.650 | 55 credited | 0.550 | |
| Farthest first | 0.125 | **0.510** | 14 / 14 | 0.493 | 0/2 |
| Greedy prediction | 0.225 | 0.314 | 80 / 77 | 0.467 | 0/2 |
| Z Factor default · primary | 0.300 | 0.399 | 71 / 69 | 0.334 | 0/2 |
| Z Factor with budget · secondary | **0.575** | 0.370 | 88 / **87** | **0.560** | **1/2** |

The predeclared primary policy missed both campaigns. On oxides it earned **eight fewer credited hits** than greedy prediction and ranked unseen designs worse. The secondary policy was the only method to clear both oxide thresholds. It earned ten more credited hits than greedy and raised NDCG@100 by 0.093. On alloys the best discovery score still missed by 0.025. Choosing for coverage alone gave the best alloy ranking.

- **Alloys.** Ten initial observations, 64 choices from 604 designs and 307 reserved designs. The benchmark averages the share of standouts found across both peaks with the share found on the worse-covered peak. Greedy found 9 and 0. The default found 9 and 1. The budgeted policy found 8 and 5. The last pair gives `(13/20 + 5/10)/2 = 0.575`. [Campaign and gates](https://github.com/Open-SSI/autonomous-science-bench/tree/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials/kusne-lab/coercivity-peak-search)
- **Oxides.** Twenty-four initial observations, 192 choices from 3,419 designs and 5,039 reserved designs. We fit each of four libraries separately, with 12 new choices per library per round. The budgeted policy found 23, 12, 29 and 24 standouts. The benchmark caps each library at 28, so the credited total is **87**, from 88 actual hits. [Campaign and gates](https://github.com/Open-SSI/autonomous-science-bench/tree/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials/gregoire-lab/oer-composition-screen)

### What changed between policies?

Farthest first covers composition space. Greedy prediction takes the highest estimates. The default combines standardized predicted performance with 1.6 times novelty. The secondary policy uses weights **2.4 → 1.6 → 0.8 → 0**. The same predictor fits the final data for every method. Each policy creates its own training set. This experiment cannot identify which weight or round caused a difference.

The original program used literal weights. **After** the experiment, `--remaining` exposed the taper as a budget option. [The current runner](run.py) now calls that interface, including the original default without a budget. [The replay](check.py) compares hashes of ordered batches against the original run before accepting the numerical scores. Each digest covers four ordered lists of sample IDs encoded as compact JSON in UTF-8.

The plan and methods were committed before revealing the outcomes in our checkout. Benchmark instructions, candidate features and verifier code were public. Only earlier batches and free observations supplied the planner's labels. This is procedural separation on two public tasks. Independent trials on new data would be needed to estimate transfer. These scores do not assess GPT-6.3, persistent reasoning or performance on a leaderboard.

## Replay

Use a full Z Factor checkout or release kit and Python 3.11+. With Git, fetch just the lab, materials data and verifiers from the pinned public repository. This executes code from that checkout. Review it first.

```sh
lab=$(mktemp -d)
git init -q "$lab"
git -C "$lab" remote add origin https://github.com/Open-SSI/autonomous-science-bench
git -C "$lab" fetch --depth=1 --filter=blob:none origin 357dbed4e81d959f9c2d415042ef910d5f1c78e4
git -C "$lab" sparse-checkout set --no-cone '/runtime/asb_lab/' '/tasks/materials/*/*/tests/' \
  '/tasks/materials/*/*/environment/data/' '/tasks/materials/*/*/environment/lab/campaign/' \
  '/tasks/materials/*/*/LICENSE.md'
git -C "$lab" checkout --quiet --detach FETCH_HEAD
python3 -IBS evaluation/materials/check.py "$lab"
```

To also run the unmodified upstream local grader, put **Deno 2.9.4** on `PATH` and add `--deno` to the last command. This creates fresh, isolated JavaScript workers for each prediction and can take several minutes. An upstream rejection based on performance is an expected scientific result. A time limit, invalid order, missing score or different result fails the replay.

[score.py](score.py) submits the lab ledger to the upstream validator, uses the task scoring functions and recalculates both metrics independently. It checks model file integrity. The default check uses Python predictions. The Deno route also grades the actual [JavaScript predictor](predict.js). The initial Mac runs completed numerical scoring for every trajectory. The Deno 2.9.4 grader completed on all four alloy cases, returned an execution error on the default oxide case and reached its 240-second limit on the other three oxide cases. The Python and JavaScript predictions evaluated separately had identical rank order on all 21,384 entries, within 10⁻¹² score units. [Linux verification](../../.github/workflows/check.yml) repeats the upstream grader with the original limits on planner changes.

## Sources and reuse

The repository stores aggregate results and hashes. Retrieve raw measurements under their own terms from the benchmark. The alloy dataset has an [unresolved redistribution license](https://github.com/Open-SSI/autonomous-science-bench/blob/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials/kusne-lab/coercivity-peak-search/LICENSE.md). Credit [Wang et al. (2022)](https://doi.org/10.1093/oxfmat/itac006) for the reference dataset and [Yoo et al. (2006)](https://doi.org/10.1016/j.intermet.2005.05.013) for the underlying material.

The oxide campaign adapts [Gregoire et al., CaltechDATA (2020)](https://doi.org/10.22002/D1.1345) and [Rohr et al. (2020)](https://doi.org/10.1039/C9SC05999G), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [campaign attribution](https://github.com/Open-SSI/autonomous-science-bench/blob/357dbed4e81d959f9c2d415042ef910d5f1c78e4/tasks/materials/gregoire-lab/oer-composition-screen/LICENSE.md) describes its transformations.
