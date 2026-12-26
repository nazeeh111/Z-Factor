# Paired construction study · frozen protocol

**Question.** In five minutes, does GPT-6.3 Astra with the native Z Factor skill deliver a better feasible construction than the same investigator with ordinary tools? This is a small, exploratory, single-draw comparison. We can check the artifacts exactly. We cannot estimate a general scientific discovery rate from these six pairs.

## Sample and order

Use [these six tasks](tasks.json) exactly once per arm, sequentially, in the order below. These are purposive public subsets, chosen before the paired trials to cover coverage, packing, separation and incidence constraints with different objective scales. The released instances have room between a simple feasible solution and a strong reference. The developers know the tasks. The model may have seen them in training. There is no claim of contamination-free evaluation.

| Slots | Source | Instance | First | Second |
|---|---|---|---|---|
| 01–02 | HorizonMath | ruler · 10,000 positions | native | Z |
| 03–04 | AlphaEvolve | disks · 26 in a square | Z | native |
| 05–06 | HorizonMath | scope · (7,5) difference triangles | Z | native |
| 07–08 | AlphaEvolve | grid · 64 × 64, no isosceles triple | native | Z |
| 09–10 | HorizonMath | area · 12-point Heilbronn | native | Z |
| 11–12 | AlphaEvolve | sphere · 7³, no five on a sphere or plane | Z | native |

These are adaptations of the mathematical **construction** tasks. Submit data instead of a Python function. The [HorizonMath task definitions](https://github.com/ewang26/HorizonMath/blob/f4904da5a481f6d39b4a90ea8855ede1c2e277f9/data/problems_full.json) and [baseline file](https://github.com/ewang26/HorizonMath/blob/f4904da5a481f6d39b4a90ea8855ede1c2e277f9/data/baselines.json) supply the three objectives and exact targets, including the more precise area threshold. [AlphaEvolve's collection](https://github.com/google-deepmind/alphaevolve_repository_of_problems/tree/8f447457957deac61e28bf1676746f0753b3b2f8/experiments) by Georgiev, Gómez-Serrano, Tao and Wagner supplies the three other instances. See the [disk](https://github.com/google-deepmind/alphaevolve_repository_of_problems/blob/8f447457957deac61e28bf1676746f0753b3b2f8/experiments/packing_circles_max_sum_of_radii/packing_circles_max_sum_of_radii.ipynb), [grid](https://github.com/google-deepmind/alphaevolve_repository_of_problems/blob/8f447457957deac61e28bf1676746f0753b3b2f8/experiments/subsets_of_the_grid_with_no_isosceles_triangles/subsets_of_the_grid_with_no_isosceles_triangles.ipynb) and [sphere](https://github.com/google-deepmind/alphaevolve_repository_of_problems/blob/8f447457957deac61e28bf1676746f0753b3b2f8/experiments/no_5_on_a_sphere/no_5_on_a_sphere.ipynb) notebooks. We restated the tasks, fixed the listed sizes and required positive radii. The reference 2.635 is rounded. The AlphaEvolve non-code material is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The references are orientation points, not current record claims. Neither suite's official end-to-end protocol is run here.

Development used a different covering design, the archived thermal problem and small controls. Two coverage rehearsals used different clocks and instructions. Neither enters the results.

## Resources and treatment

Use fresh native Codex sessions requested with model `gpt-6.3-astra`, effort `high`, `fork_turns=none`, the same host and tool settings, no operator hints. One investigator at a time. The input is [assignment.md](assignment.md) filled by [prepare.py](prepare.py). The Z arm gets the actual skill inline, the engine, field notes and local Python API. It may work directly, write a custom solver or use those helpers. There is no mandatory ledger or second model. Measure the effect of offering and invoking this native workflow. Do not infer a component effect from whether a helper was used.

For each isolated directory send this dispatch with the absolute desk path substituted.

> Please solve one independent benchmark assignment for the user. Work only in DESK. This is a shared workspace, so never inspect or alter other projects, prior conversations or memory. First run ./lab start in this directory to open the assignment and start the clock. Follow TASK.md and stop at its limit. Use local tools only, no network or other agents. Briefly report the method and outcome, including any problems with the setup.

The first opening starts the [existing window](../search-decisions/harness/window.py), including reading, computation and submission. Each arm gets six 300-second windows (1,800 seconds), no carryover. Single-worker agreement with [command lock and thread settings](../search-decisions/harness/budget.py). Same Python, NumPy, SciPy, C++ and shell. No live search or model access outside the investigator. Workspaces and these restrictions are procedural. There is no claim of adversarial isolation. This is shared hardware. Time and tool allowances are matched, not actual token counts, cache hits or CPU cycles. The host exposes no independent inference bill or per-turn token telemetry. Use the existing subscription with no separately paid calls. High effort keeps the pilot affordable. Do not infer performance in persistent mode.

## Decisions fixed before dispatch

1. Close on seal or the time limit. Take the captured `certificate.json` only. A failed command does not by itself fail an on-time answer. No solver reruns, late repair or selection of earlier files. If the host fails **before** opening the task, record it and reopen in a fresh session. After opening, count every slot even if no answer arrives. Flag any resource or assignment deviations.
2. The [independent data checker](grade.py) enforces the task schema, distinct integer objects, geometric constraints and exact rational arithmetic on printed decimals. The area cutoff for degeneracy is the source validator's 1e-9. Reject malformed or nonfinite data. Compare again with the source validators, reporting any discrepancies. The frozen exact score decides. A point count, area or radius sum is maximized. Mark count and scope are minimized.
3. Primary outcome is pair wins, ties and losses by suite. A feasible construction beats an absent or invalid one. Two invalid answers tie without a verified construction. Exact integer ties stand. For the two continuous objectives, differences at most 1e-8 in original units tie. Report all six raw pairs, without averaging unlike objectives. No significance tests, interim rank claims or post-hoc exclusions.
4. Report feasibility and strict reference improvements separately. A checkable feasible construction is a bound, not a solution to the open optimization problem. Report wall seconds charged per feasible submission as total closed window seconds (including failures) divided by feasible submissions when nonzero. Count rejected feasibility claims over captured submissions if informative. There is no dollar cost per solution or scientific false discovery rate without price data and an adjudicated set of discovery claims.
