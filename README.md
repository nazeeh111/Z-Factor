# <img src="docs/media/masthead.svg" width="960" alt="Z-Factor: autonomous scientific discovery">

**Turn a research question into an experiment another scientist can rerun.** Z-Factor is a lightweight framework for autonomous scientific discovery. Your AI agent chooses the method. Z-Factor helps it keep competing designs, resume a search and trace which conclusions depend on a corrected measurement.

[Install](#install) · [Offline kit](https://github.com/nazeeh111/Z-Factor/releases/latest) · [Reproduce a result](#reproduce-a-result) · [Astra comparison](#six-construction-problems) · [Paper](paper/paper.pdf) · [LaTeX](paper/source.zip) · [Contribute](CONTRIBUTING.md)

## Reproduce a result

**Can a hotter system relax faster with a narrower range of transition rates?** In a five-level model, the hotter preparation excites less of the slowest decaying mode even though every three-level test points the other way. This is a form of the [Mpemba effect](evaluation/frontiers/thermal-limits/question.md).

The key observation came from the earlier witness. Its slow mode has equal values at levels 4 and 5. Changing the edge between them preserved that mode and cut the fastest-to-slowest rate ratio from 91,039 to 17,068. Searching the remaining parameters brought it to **8,898**, a 90.23% reduction overall.

[![Three checked designs. The rate ratio falls from 91,038.70 to 17,068.05 to 8,897.85. The slow-mode gain moves from 1.467% to 1.400%.](docs/media/rate-range.svg)](examples/thermal/README.md)

The [exact checker](examples/thermal/check.py) verifies that the mode remains the slowest and that both normalized rate residuals exceed 0.00119 on all ten triples. The late-time amplitude gain remains above 1.4%. A [follow-up proof](evaluation/frontiers/rate-range/README.md) gives the sharp exponential growth rate of the required ratio as levels are added at fixed small margins. These are results in a mathematical model.

Reproduce all three designs offline from the [release kit](https://github.com/nazeeh111/Z-Factor/releases/latest) or a full checkout. The sparse install below leaves out evaluation/, so this command is not available there. Unpack the kit and run the command from the extracted folder, or run it from the repository root of a full checkout. The engine runs on Python 3.10+. This offline check needs Python 3.11+.

```sh
python3 -IBS evaluation/frontiers/rate-range/verify.py
```

[Repeat the search](examples/thermal/README.md#repeat-the-search) · [Pause and resume](examples/thermal/README.md#pause-and-resume) · [Save and export the result](examples/thermal/README.md#replay-the-witness) · [Inspect the exact witness](examples/thermal/answer.json) · [Test an invalid one](tests/test_thermal.py)

## Install

Use the agent you already have. The engine runs on macOS or Linux with Python 3.10+ and no third-party packages. Offline checks under evaluation/ need Python 3.11+ and the release kit or a full checkout. Ask your agent to install Z-Factor from this repository or run these commands in a new project.

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/nazeeh111/Z-Factor .z-factor/engine
git -C .z-factor/engine sparse-checkout set .agents catalog integrations docs examples
./.z-factor/engine/research --setup --project . </dev/null
```

The sparse install leaves out the evaluation archive. Commands that read evaluation/, including evaluation/frontiers/rate-range/verify.py, need the release kit or a full checkout. It registers the project skill for Codex or OpenCode. For Claude Code add `--host claude-code` to setup. [Existing installation](docs/connect.md#saved-preferences) · [Other hosts and model commands](docs/connect.md#run-a-model-command)

> Use Z-Factor to reproduce Figure 2 from this paper. Vary the least certain assumption and test whether the conclusion changes. Leave a result I can check and a run I can resume.

A short question can stay in one chat. For a longer investigation, keep a run. Use `./.z-factor/engine/research --progress` to find it.

| When research gets stuck | What you can do |
|---|---|
| Every search returns a similar design | [Keep alternatives](docs/discovery.md) that fail in different ways. Supply your own proposal and scorer. The local search can restart from saved witnesses. |
| An old idea looks useful | [Reopen earlier evidence](CLI.md#effort-direction-and-prior-work) and test whether the assumptions still apply. |
| A measurement changes | [Trace and retest](CLI.md#trace-a-claim-and-test-a-correction) the affected conclusions, keeping the original record. |

## Six construction problems

We ran GPT-6.3 Astra at **high reasoning effort** on two public problem sets. Each workflow had one fresh session per problem, the same solver tools and a 300-second allowance. We compared the quality of the submitted constructions. **Z-Factor won three pairs, native Astra won one and two tied.**

| Benchmark or measure | Astra 6.3 | Astra 6.3 + Z-Factor | Difference |
|---|---:|---:|---:|
| HorizonMath · pairs won | 1/3 | 1/3 | 0 |
| AlphaEvolve · pairs won | 0/3 | 2/3 | +2 |
| **Pairs won overall** | 1/6 | 3/6 | +2 |
| Verified feasible constructions | 6/6 | 6/6 | 0 |
| Time per feasible construction ↓ | 274.6 s | 272.8 s | -1.8 s |

All 12 constructions passed the exact checker and the original validators. The Z-Factor sessions received the skill and could choose their own solvers. The saved solver code never imports the optional search helper. These six pairs cannot establish a general advantage or tell us which tool caused a win. Charging through one late capture [reverses the timing order](evaluation/astra/README.md#what-was-matched). Persistent reasoning was outside this comparison.

[![Two verified packings of 26 disks. Native Astra submitted a radius sum of 2.630861137 and Astra with Z-Factor submitted 2.635977395.](evaluation/astra/packing.svg)](evaluation/astra/README.md)

The lines connect disks separated by at most one millionth of the square's side. The Z-Factor submission won this pair. [ASI-Evolve reports a higher sum in Table 4](https://arxiv.org/html/2603.29640v1).

[All submissions and times](evaluation/astra/README.md) · [Frozen protocol](evaluation/astra/protocol.md) · [Benchmark selection](evaluation/astra/selection.md) · [Historical comparisons](evaluation/README.md#historical-comparisons)

## More results to challenge

**[Can you beat 8,897.85?](CONTRIBUTING.md#improve-the-five-level-chain)** Keep the gain and both margin requirements. A smaller example, an obstruction or a correction to the proof would all advance the question.

| Question | Evidence and limits |
|---|---|
| How many nodes can four ports reach in three hops? | [Two searches exclude 48](evaluation/frontiers/network48/README.md) under the written graph reductions. A 41-node construction leaves **41 to 47**. |
| How long can an induced path in a 9-cube be? | [Two implementations support at most 219 edges](evaluation/frontiers/prefix/README.md) under earlier forest bounds. They share lower-dimensional code. [Why a timed improvement earned no credit](evaluation/prior-credit/README.md). |
| What must change to improve a job-shop schedule? | For the archived Ta32 instance, a better schedule must change [at least 14 machine orders](evaluation/frontiers/ta32/README.md) and [reverse at least 38 pairs](evaluation/frontiers/movement/37.md). |
| Does reducing information sharing help reconstruction? | [A negative result](evaluation/into-the-unknown/README.md) with held-out comparisons and a substantial training cost. |

These investigations span earlier workflows and later proofs. The archive distinguishes what the timed agents produced, what follows from prior work and what was established afterwards. The header curves show [slow-mode amplitudes for five through nineteen levels](evaluation/frontiers/rate-range/README.md), offset for readability.

[Research archive](evaluation/README.md) · [Design rationale](docs/discovery-research.md) · [CLI](CLI.md) · [How to contribute](CONTRIBUTING.md) · [Cite](CITATION.cff) · [MIT license](LICENSE)
