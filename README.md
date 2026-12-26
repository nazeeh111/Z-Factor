# <img src="docs/media/masthead.svg" width="960" alt="Z-Factor: autonomous scientific discovery">

**Turn your AI agent into a research engineer.** Give it a conjecture, a design target or an experiment budget. Get back a result you can test, a record of failed attempts and a precise starting point for the next investigation.

Z-Factor is a lightweight, model-independent Python framework for **autonomous scientific discovery** in mathematics, physics and engineering. Your agent chooses the method. Z-Factor runs your checks, saves the strongest comparable results and shows which claims depend on changed inputs.

[Download the kit](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.2/z-factor-2026.12.26.2.zip) · [Install](#install) · [Solve a problem](docs/problems.md) · [Check a discovery](#a-result-you-can-challenge) · [Plan experiments](#which-four-would-you-test) · [Benchmarks](#benchmarks) · [CLI](CLI.md)

## Can you add one more node?

**41 nodes work. More than 47 is impossible. Can you build 42?** Each node has four ports. Every pair must be connected in three hops or fewer.

On [December 17](https://github.com/nazeeh111/Z-Factor/commit/2a52f0ef02080509eb4c59eb6d8cf007f74b9c94), Z-Factor recorded a [computer-assisted upper bound of 47](evaluation/frontiers/network48/README.md). On December 25, [Leaps in Bounds](https://leapsinbounds.org/constants/degree-diameter-4-3/) recorded the same bound with a [separate Lean proof by calderaprime and Claude](https://github.com/daniel-munro/leaps-in-bounds/pull/825). The methods differ. Our calculation depends on its written reductions. We make no priority claim.

**[Download the interactive network lab](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.2/network-lab.html)** and open it in a browser. Change two links, inspect each failed path or test your own graph. Everything runs locally.

To keep a run for your agent, use the extracted kit or a checkout. You need Python 3.10+ on macOS or Linux. No API key or third-party packages required. Offline checks under `evaluation/` need Python 3.11+ and the release kit or a full checkout.

```sh
./research --demo networks --run research-runs/network
```

The demo first solves a smaller case. With three ports and two hops, **10 nodes** are possible and 11 are impossible. Then it searches all **3,075** ways to insert a node by removing two disjoint links from the supplied network. A separate checker tests the best design. All 42 nodes meet the port limit. **Six of 861 pairs fail the distance test.**

<a href="examples/networks/README.md"><picture><source media="(max-width: 600px)" srcset="docs/media/network-small.svg"><img width="960" src="docs/media/network.svg" alt="A shortest-path tree from the added node, 41. Nodes 0 and 26 lie outside the dashed three-hop limit. A shortest path to 0 goes through 6, 9 and 10."></picture></a>

**How much has to change?** A [larger computer-assisted search](evaluation/frontiers/network-upgrade/README.md) excludes upgrades that lose seven or fewer of the original 82 links, even after relabeling. Two programs covered all 3,801,756,816 seven-link deletion sets. Any successful upgrade would have to replace **at least eight old links**. Whether 42 nodes are possible remains open.

Your run keeps the working graph, the counting argument and the failed candidate. A different agent can pick up all three.

```sh
./research --handoff research-runs/network
./research --progress research-runs/network --attempt 2
./research --resume research-runs/network
```

The last command returns the next request for your agent. The local demo uses no language model. It tests constructions and an elementary counting bound. The proofs of 47 are separate. [Inspect every edge](examples/networks/open/ports.txt) · [See the stronger bounds and prior searches](examples/networks/README.md) · [Try a different approach](CONTRIBUTING.md#build-a-better-network)

## Install

Ask your coding agent to **install [Z-Factor](https://github.com/nazeeh111/Z-Factor) in this project** or run the following from the root of a new project. The sparse checkout leaves the research archive on GitHub. Use a full checkout or the kit for commands that read `evaluation/`, including `evaluation/frontiers/rate-range/verify.py`.

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/nazeeh111/Z-Factor .z-factor/engine
git -C .z-factor/engine sparse-checkout set .agents catalog integrations docs examples
./.z-factor/engine/research --setup --project . --defaults
```

This registers the [skill](.agents/skills/z-factor/SKILL.md) for Codex or OpenCode. For Claude Code add `--host claude-code` to the last command. [Upgrade an existing project](docs/connect.md#saved-preferences) · [Connect another model](docs/connect.md#run-a-model-command) · [Offline downloads](https://github.com/nazeeh111/Z-Factor/releases/latest)

**Give your agent a problem in plain language**

> Use Z-Factor to reproduce the strongest result in this project. Find an assumption that confines the search. Change it, run a test that could disprove your idea and leave a way to check or continue the work.

## From solved problems to open research

A coding agent can run a test suite before proposing a patch. In research, the test itself often needs to be designed. Start with a result whose answer you know, then check that a plausible wrong answer fails.

| Your question | What your agent can do | Working example |
|---|---|---|
| Can we reproduce this? | Recover a construction and check it against the original constraints. | [A maximum-size network](examples/networks/README.md) |
| Is this conjecture false? | Search for a counterexample, isolate the failing case and export it for replay. | [Five-level thermal relaxation](examples/thermal/README.md) |
| Could a different approach work? | Keep competing designs, change representation or exploit a symmetry. | [Search and optimization](docs/discovery.md) |
| Which designs should we test next? | Balance predicted performance and unexplored regions under a measurement budget. | [Active learning on real data](#which-four-would-you-test) |
| Does a correction change the result? | Trace affected claims and rerun the checks that depended on the old evidence. | [A changed measurement](CLI.md#trace-a-claim-and-test-a-correction) |

### Continue an investigation

Bring a question or use a [problem folder](docs/problems.md) with an objective and a trusted verifier. The installed launcher is `./.z-factor/engine/research`. Commands here use `./research` from the kit or checkout.

```sh
./research --native --problem examples/networks/open --run research-runs/first
./research --submit research-runs/first answer.json
./research --progress research-runs/first
./research --handoff research-runs/first
```

Your agent reads the first request, then writes [`answer.json` with its request ID and candidate](docs/problems.md#start-with-a-checker). It can [search permitted prior work](CLI.md#effort-direction-and-prior-work) and inspect both sides of a checked integer bound. For a new question, replace `--problem examples/networks/open` with `--goal-file question.md`.

Review project commands before running them. A verifier certifies only what it tests. Without an applicable check, the claim stays open.

## A result you can challenge

**Can a hotter system relax faster if you narrow its range of transition rates?** In a five-level model of the [Mpemba effect](evaluation/frontiers/thermal-limits/question.md), the hotter preparation excites less of the slowest decaying mode even though every three-level test points the other way.

An earlier search reached a fastest-to-slowest rate ratio of 8,897.85. At those same energies, two fixed conductances made any improvement impossible within its search space. Freeing one cut the ratio to **4,877.33**, a **45.2% reduction**, while improving both the gain and the smallest triplet margin.

<a href="examples/thermal/README.md"><picture><source media="(max-width: 600px)" srcset="docs/media/chains-small.svg"><img width="960" src="docs/media/chains.svg" alt="Rate ratios fell from 91,038.70 to 17,068.05 and then 8,897.85. New constructions give 4,877.33 at fixed energies and 4,351.29 with new energies."></picture></a>

The second design brings two levels much closer together. Both designs pass all 20 residual tests and reach a **1.401% late-time amplitude gain**. A nearby design at 4,340.92 fails. These are mathematical constructions with no claim of optimality or laboratory observation.

**[Inspect all 60 residuals offline](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.2/thermal-lab.html)** across both designs and the rejected candidate. Filter for failures to find the two triples that miss the threshold.

**[Download the checked witnesses](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.2/thermal-chains.zip)** or rebuild them from a checkout or the kit. The last command exports an archive and tests it in a separate directory.

```sh
D=examples/thermal
out=$(mktemp -d)
python3 -IBS "$D/refine.py" | ./research --record - --goal-file "$D/refinement.txt" \
  --config "$D/refinement.json" --run "$out/run"
./research --export "$out/run" --attempt 1 --test-replay --out "$out/chains.zip"
```

[Derivation](examples/thermal/README.md#what-blocked-the-old-search) · [Exact checker](examples/thermal/check.py) · [Independent matrix check and rejected designs](tests/test_refinement.py) · [Try to beat the result](CONTRIBUTING.md#improve-the-five-level-chain)

## Which four would you test?

You know the strength of six concrete mixtures. You have 97 more to choose from and a budget of 16 tests. Picking the four highest estimates would miss the strongest mix in the first round. Z-Factor spends one slot on **M049**, ranked **31st** by predicted strength.

<a href="examples/mixtures/README.md"><picture><source media="(max-width: 600px)" srcset="docs/media/mixtures-small.svg"><img width="960" src="docs/media/mixtures.svg" alt="M049 was estimated at 35.13 MPa and measured 58.53 MPa, the highest strength among 103 mixes. The other measurements are shown after the fact."></picture></a>

**[Download the interactive demo](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.2/z-factor-demo.html)** and open it offline in your browser. Switch strategies, reveal each batch and save the table at any step. Or run these commands in the kit or checkout.

```sh
./research --demo
./research --demo --table 0 | ./research --suggest - --batch 4 --remaining 16
```

Built by [Nazeeh Abdul-Hadi](https://nazeeh111.github.io/).

The second command rebuilds the first decision from the six readings alone. Each pick includes its estimated strength, rank and novelty under the fitted model. These are [recorded UCI measurements](examples/mixtures/README.md) in a simulated order. This example was used in development.

<details>
<summary><strong>Use your own CSV or call the single-file Python planner</strong></summary>

### Bring your data

Use a CSV with `id`, numeric features and a final `score`. A blank score is available. Mark an outstanding test `pending`. Pass the number of **uncommitted** tests as `--remaining`. The planner proposes rows without editing your file or placing orders.

```sh
./research --suggest experiments.csv --batch 4 --remaining 16
```

For Python, download [zfactor.py](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.2/zfactor.py) next to your script. No setup required.

```python
from zfactor import suggest

designs = {"A": [30, 2], "B": [40, 3], "C": [60, 2],
           "D": [40, 4], "E": [30, 3], "F": [60, 4]}
plan = suggest(designs, {"A": 7.1, "D": 8.3}, pending=["B"], batch=2, remaining=3)
print(plan.ids)
print(plan.predict([50, 3]))  # estimate in the original units
```

[CSV and Python guide](docs/experiments.md) · [Search with your own scorer](docs/discovery.md#keep-useful-alternatives-in-python) · [Connect a verifier](examples/plug-in/README.md)

</details>

## Benchmarks

### GPT-6.3 Astra on six construction problems

GPT-6.3 Astra at **high** reasoning effort ran once per problem per workflow, with equivalent solver tools and 300 seconds per session. Each pair was decided by the quality of the verified construction. The study used the earlier Z-Factor skill and predates the planner and the new bound tracking.

| Pairs won | Astra 6.3 | Astra 6.3 + Z-Factor | Difference in wins |
|---|---:|---:|---:|
| HorizonMath | 1/3 | 1/3 | 0 |
| AlphaEvolve | 0/3 | 2/3 | +2 |
| **Overall** | **1/6** | **3/6** | **+2** |

Two pairs tied. All 12 submissions passed both the exact checks and the upstream validators. The sample is small, the [timing order depends on one late capture](evaluation/astra/README.md#what-was-matched), and persistent reasoning was outside this comparison. The results do not establish a general advantage.

[Inspect both packings](evaluation/astra/packing.svg) · [All submissions, timings and scores](evaluation/astra/README.md) · [Benchmark selection](evaluation/astra/selection.md) · [Historical comparisons](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/README.md#historical-comparisons)

### Selecting experiments on Autonomous Science Bench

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

[More research to challenge](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/README.md#investigations-to-reproduce) · [Research behind the design](docs/discovery-research.md) · [Contribute](CONTRIBUTING.md) · [Cite](CITATION.cff) · [MIT license](LICENSE)

<sub>The header shows [slow-mode amplitudes](evaluation/frontiers/rate-range/README.md) for five through nineteen levels, offset for comparison.</sub>
