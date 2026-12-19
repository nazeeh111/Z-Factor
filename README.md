# <img src="docs/media/masthead.svg" width="960" alt="Z Factor">

**Z Factor is a research harness for coding agents.** Start with a paper, an open question or an interrupted experiment. Keep claims, assumptions, failed attempts and runnable checks together in a local project. When an input changes, trace the conclusions that relied on it and recheck them.

[Read the paper](paper/paper.pdf) · [LaTeX source](paper/source.zip) · [Replay the comparison](evaluation/reanalysis/README.md#reproduce-the-comparison) · [Command reference](CLI.md)

## Start in your project

Open a project in Codex, OpenCode, Claude Code or another agent that can read local files and run commands. Paste this into the chat.

```text
Install Z Factor in this project from https://github.com/nazeeh111/Z-Factor.
Check that I can start and resume a question without spending a research round.
```

Attach a paper and ask, “Can you reproduce Figure 2 from the parameters in the caption?” For a longer investigation, ask the agent to **keep a research run**. Return with new measurements to see which conclusions change.

[Project setup](docs/connect.md#set-up-z-factor-in-a-project) · [Resume from notes](docs/connect.md#continue-work-already-in-progress) · [Connect a model command](docs/connect.md#run-a-model-command)

## What has been checked?

[**When does a research harness help after the evidence changes?**](paper/paper.pdf) · Nazeeh Abdul-Hadi

In [96 assignments on 12 matched cases](evaluation/reanalysis/README.md), agents had to reconcile revised measurements and choose a design that could withstand any two failures. All four workflows solved every case. Native use had the shortest average wait for a verified answer.

| Workflow | Verified by 4 min | Mean first result | Elapsed per success |
|---|---:|---:|---:|
| Native | 24/24 | 86.71 s | 138.71 s |
| Previous release | 24/24 | 96.03 s | 163.79 s |
| Z Factor | 24/24 | 95.83 s | 168.26 s |
| AutoResearch | 24/24 | 121.83 s | 191.75 s |

In a [second experiment](evaluation/reanalysis/components/README.md), agents had to name their reserves before learning which items failed. All 48 attempts succeeded. Showing the research instructions added 3.28 seconds on average, with substantial uncertainty (*p* = 0.51). Both experiments used one model service. Neither established a discovery advantage.

**When did reuse pay?** In [scripted updates](evaluation/reanalysis/README.md#when-did-rechecking-pay), selectively rechecking one changed design used less CPU than recomputing all six. Direct recomputation won when four changed. A simple file cache was fastest in both settings.

From a checkout with Python 3.11 or newer, reproduce the comparison and check [why two failures can require seven reserves](evaluation/reanalysis/seven.md).

```sh
python3 -IBS evaluation/reanalysis/report.py
python3 -IBS evaluation/reanalysis/seven.py
```

## Continue after a correction

From a standalone checkout, use the following commands. In an installed project, replace `./research` with `./.z-factor/engine/research`. Replace `RUN` with your run directory. Review the configured verifier and its inputs before running code from someone else's project.

```sh
./research --progress
./research --recall RUN --find "sensor offset"
./research --trace RUN --impact
./research --retest RUN --claims
./research --resume RUN
```

The trace shows which evidence changed and which claims lost support. Retest runs the verifier and returns current claims with their assumptions and sources. To record a change in interpretation, add `--context "…"` when resuming.

[Register inputs and prior bounds](CLI.md#trace-a-claim-and-test-a-correction) · [When literal search helped](evaluation/recall/interference/README.md) · [Compare reuse with a fresh start](evaluation/repair-transfer/README.md)

## Investigations and follow-up proofs

The archive preserves research under the original X Factor name. In [32 timed investigations](evaluation/frontiers/limits/README.md), native use and AutoResearch each reached a verified milestone in 6 of 6 assignments. Both X Factor versions and a shorter skill reached 5 of 6 each. MathRSI reached 2 of 2 in mathematics. Requiring explicit delivery reverses one ranking in [a separate audit](evaluation/reanalysis/audit.md). The original snapshot rule governs the historical result.

<details>
<summary>Explore the mathematics, physics and engineering results and their limits</summary>

| Research question | Result and limit |
|---|---|
| How much must a narrower 343-term admissible tuple change? | [At least 30 entries](evaluation/frontiers/limits/results/math/paper-06/report.md) of the supplied record, assuming the published 342-term catalogue is complete. The [prior-work review](evaluation/frontiers/limits/prior/math/REVIEW.md) explains the weaker bound without that premise. |
| Can a four-state system reverse its thermal relaxation when every triplet test fails? | [An exact boundary](evaluation/frontiers/limits/results/physics/paper-08/report.md) relates energy span to preparation temperature for strict reversal. A [separate check](evaluation/frontiers/limits/prior/physics/REVIEW.md) covers prescribed margins and corrects a decimal inequality. |
| How many endpoints can four ports serve in three hops? | Three arguments across the comparison support [41 to 48 vertices](evaluation/frontiers/limits/prior/engineering/REVIEW.md). The supplied arguments leave 42 unresolved. |

These are findings across several workflows. Publication priority remains unverified. The [research archive](evaluation/README.md) separates trial results, earlier implications and later work.

### What we found after the trials

- At hot and cold inverse-temperature ratios 0.10 and 0.15, a [five-level thermal system](evaluation/frontiers/thermal-limits/README.md) achieves a **1.47% gain** in slow-mode amplitude under strict triplet failure. The four-level argument excludes positive gain at that hot ratio. The exact witness can be checked, registered and exported offline.
- For a [network with four ports per node and a three-hop limit](evaluation/frontiers/network48/README.md), a computer-assisted argument lowers the upper bound from 48 to **47 nodes**. A second search independently excludes 48. The best checked construction has 41. Both searches rely on the written graph reductions.

### Earlier results and follow-up proofs

- **Paths in a 9-cube.** The best timed proof improved 255 to 250. A [prior table already implies 247](evaluation/prior-credit/README.md), so this earned no discovery credit. [Lean checks the 247 deduction and a later 244 argument](evaluation/frontiers/face-limits/README.md). Two later searches support **at most 219 edges** under the earlier forest bounds. They share lower-dimensional code. [First search](evaluation/frontiers/cube219/README.md) · [Second implementation](evaluation/frontiers/prefix/README.md) · [Fresh Linux replay](https://github.com/nazeeh111/Z-Factor/actions/runs/49442522261/job/152195292086)
- **Numerical semigroups.** With four left primitives $m,m+1,a,b$, the Eliahou number is nonnegative for [every residue through depth 24](evaluation/frontiers/depth/README.md). The proof characterizes equality. A [separate criterion at any depth](evaluation/frontiers/depth/review/PATHS.md) needs an additional hypothesis. These checks leave the unrestricted case unresolved.
- **Ta32 scheduling.** A shorter schedule must change [at least 14 machine orders](evaluation/frontiers/ta32/README.md) and [reverse at least 38 pairs](evaluation/frontiers/movement/37.md). The archived bounds were 1774 to 1783.
- **Reproducing a paper.** The [three-state cooling example](evaluation/frontiers/physics/README.md) reproduces near time 8.4317. Its printed heating parameters give no strict reversal under the specified divergences. [Four-page note](evaluation/frontiers/physics/mpemba.pdf) · [Rounding analysis](evaluation/frontiers/power/README.md)
- **A negative result.** [Reducing information sharing between color channels](evaluation/into-the-unknown/README.md) cost 8.5–25.1 times the training CPU of ordinary consensus, including diagnostic work. The two unused draws split on training and test losses.

[All trial costs](evaluation/frontiers/limits/results.md) · [Why the skill is shorter](evaluation/skill-transfer/README.md)

</details>

## Replay a checked result

Try a small complete investigation offline. From the repository root on a POSIX system with Python 3.10 or later, run the bundled scripted example.

```sh
python3 -S examples/plug-in/test.py
```

<img src="docs/media/route-certificate.svg" width="470" alt="The route S to A to B to T costs 2 + 1 + 4. Other edges are S to B for 4, B to A for 1 and A to T for 6.">

The solver finds a route costing **7**. A separate checker labels S, A, B and T with 0, 2, 3 and 7. Every edge costs at least the increase in its label, so every route from S to T costs at least 7. The replay also rejects a route costing 8 claimed as optimal and a certificate submitted for a changed question. [Inspect the checker](examples/plug-in/check.py) · [Use your own problem](examples/plug-in/README.md)

[Research archive](evaluation/README.md) · [Export a checked finding](docs/passes.md#reproduce-a-checked-certificate-on-another-machine) · [Prepare a paper](docs/paper.md) · [CLI reference](CLI.md) · [MIT license](LICENSE)
