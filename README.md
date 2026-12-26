# <img src="docs/media/masthead.svg" width="960" alt="Z-Factor: autonomous scientific discovery">

**Give your AI agent a research question and an experiment budget.** Z-Factor helps it decide what to test next, resume from the strongest result and leave evidence another scientist can check.

Use your own agent, solver and data. The planner and design search fit in [one Python file](zfactor.py). The full framework runs on macOS or Linux with Python 3.10+ and no third-party packages. Offline checks under evaluation/ need Python 3.11+ and the release kit or a full checkout.

[Download the kit](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.1/z-factor-2026.12.26.1.zip) · [Try the demo](#which-four-would-you-test) · [Install](#install) · [Check a discovery](#a-result-you-can-challenge) · [Benchmarks](#benchmarks) · [Agent guide](.agents/skills/z-factor/SKILL.md) · [CLI](CLI.md)

## Which four would you test?

You know the strength of six concrete mixtures. You have 97 more to choose from and a budget of 16 tests. Picking the four highest estimates would miss the strongest mix in the first round. Z-Factor spends one slot on **M049**, ranked **31st** by predicted strength.

<a href="examples/mixtures/README.md"><picture><source media="(max-width: 600px)" srcset="docs/media/mixtures-small.svg"><img width="960" src="docs/media/mixtures.svg" alt="M049 was estimated at 35.13 MPa and measured 58.53 MPa, the highest strength among 103 mixes. The other measurements are shown after the fact."></picture></a>

**[Download the interactive demo](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.1/z-factor-demo.html)** and open it offline in your browser. Switch strategies, reveal each batch and save the table at any step. Or run these commands in the kit or checkout.

```sh
./research --demo
./research --demo --table 0 | ./research --suggest - --batch 4 --remaining 16
```

Built by [Nazeeh Abdul-Hadi](https://nazeeh111.github.io/).

The second command rebuilds the first decision from the six readings alone. Each pick includes its estimated strength, rank and novelty under the fitted model. These are [recorded UCI measurements](examples/mixtures/README.md) in a simulated order. This example was used in development.

## Install

Run these commands in the root of a **new project**. The sparse checkout leaves the research archive on GitHub. The sparse install leaves out evaluation/, so commands that read evaluation/, including evaluation/frontiers/rate-range/verify.py, need the release kit or a full checkout.

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/nazeeh111/Z-Factor .z-factor/engine
git -C .z-factor/engine sparse-checkout set .agents catalog integrations docs examples
./.z-factor/engine/research --setup --project . --defaults
```

This registers the skill for Codex or OpenCode. For Claude Code add `--host claude-code` to the last command. [Upgrade an existing checkout](docs/connect.md#saved-preferences) · [Other hosts and models](docs/connect.md#run-a-model-command) · [Offline downloads](https://github.com/nazeeh111/Z-Factor/releases/latest)

**Try asking your agent**

> Use Z-Factor to reproduce the main result in this project. Find an assumption the previous search took for granted. Run the smallest test that could overturn it, then leave the evidence and a way to continue.

### Bring your data

Use a CSV with `id`, numeric features and a final `score`. A blank score is available. Mark an outstanding test `pending`. Pass the number of **uncommitted** tests as `--remaining`. The planner proposes rows without editing your file or placing orders.

```sh
./.z-factor/engine/research --suggest experiments.csv --batch 4 --remaining 16
```

For Python, download [zfactor.py](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.1/zfactor.py) next to your script. No setup required.

```python
from zfactor import suggest

designs = {"A": [30, 2], "B": [40, 3], "C": [60, 2],
           "D": [40, 4], "E": [30, 3], "F": [60, 4]}
plan = suggest(designs, {"A": 7.1, "D": 8.3}, pending=["B"], batch=2, remaining=3)
print(plan.ids)
print(plan.predict([50, 3]))  # estimate in the original units
```

[CSV and Python guide](docs/experiments.md) · [Search with your own scorer](docs/discovery.md#keep-useful-alternatives-in-python) · [Connect a verifier](examples/plug-in/README.md)

## Continue an investigation

For a long investigation, your host can keep a run in the project. The same launcher starts the question, accepts a response and resumes work. Each reply quotes the current request ID. A project can add a trusted [checker or model command](docs/connect.md#run-a-model-command).

```sh
./research --native --run research-runs/first --goal-file objective.md
./research --submit research-runs/first answer.json
./research --progress research-runs/first
```

These commands assume a checkout or kit, a goal file and an agent to write the answer. In an installed project use `./.z-factor/engine/research`.

| When this happens | What to do |
|---|---|
| Every approach converges on the same design | [Keep competing witnesses](docs/discovery.md) using a feature or failure mode you define. |
| A session ends mid-search | [Inspect the saved run](CLI.md#native-agent), check the last external effect and resume. The best checked witness stays available. |
| An earlier result might transfer | [Search permitted prior work](CLI.md#effort-direction-and-prior-work) and test whether the assumptions still match. |
| A measurement changes | [Trace and retest](CLI.md#trace-a-claim-and-test-a-correction) the affected conclusions. The old record stays intact. |

A checker can certify only what it tests. Without an applicable verifier, a claim remains open. Review any project commands before running them with your permissions.

## A result you can challenge

**Can a hotter system relax faster if you narrow its range of transition rates?** In a five-level model of the [Mpemba effect](evaluation/frontiers/thermal-limits/question.md), the hotter preparation excites less of the slowest decaying mode even though every three-level test points the other way.

An earlier search reached a fastest-to-slowest rate ratio of 8,897.85. At those same energies, two fixed conductances made any improvement impossible within its search space. Freeing one cut the ratio to **4,877.33**, a **45.2% reduction**, while improving both the gain and the smallest triplet margin.

<a href="examples/thermal/README.md"><picture><source media="(max-width: 600px)" srcset="docs/media/chains-small.svg"><img width="960" src="docs/media/chains.svg" alt="Rate ratios fell from 91,038.70 to 17,068.05 and then 8,897.85. New constructions give 4,877.33 at fixed energies and 4,351.29 with new energies."></picture></a>

The second design brings two levels much closer together. Both designs pass all 20 residual tests and reach a **1.401% late-time amplitude gain**. A nearby design at 4,340.92 fails. These are mathematical constructions with no claim of optimality or laboratory observation.

**[Download the checked witnesses](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.1/thermal-chains.zip)** or rebuild them from a checkout or the kit. The last command exports an archive and tests it in a separate directory.

```sh
D=examples/thermal
out=$(mktemp -d)
python3 -IBS "$D/refine.py" | ./research --record - --goal-file "$D/refinement.txt" \
  --config "$D/refinement.json" --run "$out/run"
./research --export "$out/run" --attempt 1 --test-replay --out "$out/chains.zip"
```

[Derivation](examples/thermal/README.md#what-blocked-the-old-search) · [Exact checker](examples/thermal/check.py) · [Independent matrix check and rejected designs](tests/test_refinement.py) · [Try to beat the result](CONTRIBUTING.md#improve-the-five-level-chain)

## Benchmarks

### Selecting experiments

On two [Autonomous Science Bench materials campaigns](evaluation/materials/README.md), we replayed four policies at equal measurement budgets. The task requires finding strong designs **and** ranking unseen ones. Each row has one deterministic trajectory per campaign. A fitted predictor guided three of the four policies. No language model chose the experiments. The table shows numerical replay scores.

| Strategy | Alloy score ↑ | NDCG@20 ↑ | Credited hits ↑ | NDCG@100 ↑ | Both gates |
|---|---:|---:|---:|---:|---:|
| Thresholds | 0.600 | 0.650 | 55 | 0.550 | |
| Farthest first | 0.125 | **0.510** | 14 | 0.493 | 0/2 |
| Highest predictions | 0.225 | 0.314 | 77 | 0.467 | 0/2 |
| Z-Factor default | 0.300 | 0.399 | 69 | 0.334 | 0/2 |
| Z-Factor with budget | **0.575** | 0.370 | **87** | **0.560** | **1/2** |

The default was the primary comparison. It missed both campaigns. The prespecified budget schedule explored more early and used predictions alone in the last round. It cleared both oxide thresholds, with **87 credited hits in 192 tests**. It found 88 standouts before the per-library cap. No method passed the alloy task in 64 tests. The alloy score rewards coverage of two peaks. NDCG measures ranking quality on 307 held-out alloys and 5,039 held-out oxides.

[Frozen plan](evaluation/materials/plan.md) · [All scores and order digests](evaluation/materials/results.json) · [Replay and limitations](evaluation/materials/README.md#replay)

### Six construction problems

In a separate study, GPT-6.3 Astra at **high** reasoning effort ran once per problem per workflow, with equivalent solver tools and 300 seconds per session. Each pair was decided by the quality of the verified construction. The study used the earlier Z-Factor skill and predates the experiment planner.

| Pairs won | Astra 6.3 | Astra 6.3 + Z-Factor | Difference |
|---|---:|---:|---:|
| HorizonMath | 1/3 | 1/3 | 0 |
| AlphaEvolve | 0/3 | 2/3 | +2 |
| **Overall** | **1/6** | **3/6** | **+2** |

Two pairs tied. All 12 submissions passed both the exact checks and the upstream validators. The sample is small, the [timing order depends on one late capture](evaluation/astra/README.md#what-was-matched), and persistent reasoning was outside this comparison. The results do not establish a general advantage.

[Inspect both packings](evaluation/astra/packing.svg) · [All submissions, timings and scores](evaluation/astra/README.md) · [Benchmark selection](evaluation/astra/selection.md) · [Historical comparisons](evaluation/README.md#historical-comparisons)

[More research to challenge](evaluation/README.md#investigations-to-reproduce) · [Why these tools](docs/discovery-research.md) · [Contribute](CONTRIBUTING.md) · [Cite](CITATION.cff) · [MIT license](LICENSE)

<sub>The header shows [slow-mode amplitudes](evaluation/frontiers/rate-range/README.md) for five through nineteen levels, offset for comparison.</sub>
