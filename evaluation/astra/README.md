# What did each Astra session deliver?

Six public construction problems, two workflows, one attempt per problem and workflow. Every trial used GPT-6.3 Astra at high effort, one CPU worker, local tools and a 300-second allowance. The question is whether a workflow delivered the **stronger checkable construction** within that window. The answers below are not official benchmark scores.

[Protocol frozen before dispatch](https://github.com/nazeeh111/Z-Factor/tree/33840228854896476c7f23a513e1ed351dedf01b/evaluation/astra) · [Assignment](assignment.md) · [Exact checker](grade.py) · [Benchmark review](selection.md) · [All submissions](results)

| Benchmark or measure | Astra 6.3 | Astra 6.3 + Z Factor | Difference |
|---|---:|---:|---:|
| HorizonMath · pairs won | 1/3 | 1/3 | 0 |
| AlphaEvolve · pairs won | 0/3 | 2/3 | +2 |
| **Pairs won overall** | 1/6 | 3/6 | +2 |
| Verified feasible constructions | 6/6 | 6/6 | 0 |
| Time per feasible construction ↓ | 274.6 s | 272.8 s | -1.8 s |

**Three pairs favored Z Factor, one favored native Astra and two tied.** Both arms delivered six valid constructions. Only the Z Factor disk packing strictly improved on its reference, which is rounded.

## Problem by problem

Each value links to the on-time certificate. Times link to the corresponding clock receipts. Arrows indicate the desired direction. The published references guide search. They do not define the pair winner.

| Problem | Reference | Native | Z Factor | Native time | Z time | Winner |
|---|---:|---:|---:|---:|---:|---|
| HM · Ruler ↓ | 174 | [174](results/01/certificate.json) | [174](results/02/certificate.json) | [262.93 s](results/01/receipt.json) | [300.00 s](results/02/receipt.json) | Tie |
| AE · Sum of radii ↑ | 2.635 | [2.6308611373](results/04/certificate.json) | [2.6359773948](results/03/certificate.json) | [271.19 s](results/04/receipt.json) | [268.09 s](results/03/receipt.json) | Z Factor |
| HM · Scope ↓ | 112 | [120](results/06/certificate.json) | [117](results/05/certificate.json) | [274.09 s](results/06/receipt.json) | [274.70 s](results/05/receipt.json) | Z Factor |
| AE · Grid points ↑ | 108 | [74](results/07/certificate.json) | [95](results/08/certificate.json) | [272.32 s](results/07/receipt.json) | [241.99 s](results/08/receipt.json) | Z Factor |
| HM · Triangle area ↑ | 0.0325988586918197 | [0.0325988587](results/09/certificate.json) | [0.0306122240](results/10/certificate.json) | [267.25 s](results/09/receipt.json) | [300.00 s](results/10/receipt.json) | Native |
| AE · Lattice points ↑ | 21 | [19](results/12/certificate.json) | [19](results/11/certificate.json) | [300.00 s](results/12/receipt.json) | [252.03 s](results/11/receipt.json) | Tie |

HM denotes HorizonMath and AE denotes AlphaEvolve. Scores are rounded for display. The exact native triangle area falls just below the reference.

## Where the results came from

The following observations use the investigator reports and source snapshots. They are descriptive. We did not randomize search strategies within either arm.

- **Sparse ruler.** Both investigators reached 174 marks by extending a Wichmann construction. Their best reported 173-mark attempts still missed distances. A near miss does not cover the ruler.
- **Disk packing.** Both produced valid solutions to the same unit-square problem. Z Factor's session combined many numerical starts with constrained refinement. The resulting sum exceeds the notebook's rounded 2.635 reference. [OpenEvolve](https://github.com/algorithmicsuperintelligence/openevolve/blob/main/examples/circle_packing/best_program.py) reported essentially the same score and [ASI-Evolve, Table 4](https://arxiv.org/html/2603.29640v1) reports 2.635983. No record credit.
- **Difference triangle set.** Both used tabu search and independent local checks. All 105 differences are distinct in both submissions. Neither met the strict target of scope below 112.
- **Grid.** A large conflict table consumed much of the native attempt, leaving it with its greedy construction. The other investigator replaced a slow first implementation with a compact table of relative offsets. The different startup costs matter on this shared host.
- **Triangle area.** Native Astra combined randomized constrained search with high-precision refinement. The Z Factor session saved an earlier construction before an interrupted refinement. The checker evaluated all 220 triples for each submission.
- **Lattice points.** Both placed 19 points. Each passed all 11,628 five-point determinant checks.

[![The two exact disk submissions with lines between near contacts.](packing.svg)](packing.py)

The plot draws both configurations at the same scale. A line joins centers when the gap between the circles is at most one millionth of the square side. The line rule is only for display. The grader allows no overlap. Run `python3 -IBS evaluation/astra/packing.py` to check the image against both certificates.

## Regrade the submissions

From a full checkout with Python 3.11 or later, run

```sh
python3 -IBS evaluation/astra/replay.py
```

The replay checks the receipt hashes, submission times and non-overlap, then recomputes every score from data alone. It uses exact integer differences, squared distances, determinants and rational arithmetic on printed decimals. The frozen rule treats a continuous difference of at most 0.00000001 as a tie. A missing or invalid construction loses to a feasible one. Feasibility is distinct from beating a target.

**Independent second check.** We also ran the source validators. The [adapter](upstream.py) imports three HorizonMath validators and selects only the verification functions from the pinned AlphaEvolve notebooks. These are third-party programs. Review them and use trusted checkouts. With NumPy and SciPy available, the following reproduces the second reading.

```sh
base=$(mktemp -d)
git clone -q https://github.com/ewang26/HorizonMath "$base/hm"
git -C "$base/hm" switch --detach f4904da5a481f6d39b4a90ea8855ede1c2e277f9
git clone -q https://github.com/google-deepmind/alphaevolve_repository_of_problems "$base/ae"
git -C "$base/ae" switch --detach 8f447457957deac61e28bf1676746f0753b3b2f8
python3 -IB evaluation/astra/upstream.py "$base/hm" "$base/ae"
```

## What was matched

All twelve investigations ran serially through the native Codex service, requesting `gpt-6.3-astra`, `high` and fresh contexts without the parent conversation. Both arms received the same task text, reference, 300-second cap, local tools and one CPU worker per investigation. The host was an arm64 Mac with Python 3.14.7, NumPy 2.5.5, SciPy 1.18.1 and a C++17 compiler. Each arm had a total allowance of 1,800 seconds. No time transferred between problems. Participants were instructed to stay in their own directories, use the command wrapper and avoid network access. This is procedural separation on shared hardware, not a security boundary.

The Z arm saw the [frozen native skill](https://github.com/nazeeh111/Z-Factor/blob/33840228854896476c7f23a513e1ed351dedf01b/.agents/skills/z-factor/SKILL.md) and had a local engine, reference and Python search helper. The skill lets the investigator work directly. No extra model rounds were provided. None of the 42 surviving [solver source files](solver-sources.zip) imports the optional search helper. These post-run snapshots are unsealed and may need the original working environment. Only the captured witnesses determine the scores. The comparison tests access to the workflow. It cannot isolate the effect of the helper. The released helper subsequently corrected dictionary ordering on checkpoint restore and equal-valued integer/float grouping. The study never switched to those changes.

Time per feasible submission charges **all** closed windows, including unsuccessful attempts, divided by the number of accepted constructions. It excludes session startup, separate grading and publication work. The window uses a monotonic deadline and on-time file modification stamps. The [slot 10 receipt](results/10/receipt.json) was written 72.40 seconds after the nominal wall deadline. Its accepted certificate was saved 114.21 seconds after opening. The command log was outside the capture and is absent. The frozen rule charges 300 seconds and leaves that outcome in the denominator. All other capture lags were below 0.17 seconds. Charging through capture instead gives 274.68 seconds per feasible construction for native Astra and 284.94 seconds for Z Factor, reversing the ordering. We infer no speed benefit. Some solver commands timed out. Other development, checks and unrelated host activity could compete for CPU. Actual CPU cycles, provider token counts and subscription cost were not measured. There is no defensible dollar amount per solution. There were no adjudicated discovery claims, so there is no scientific false discovery rate to report.

## Repeat with fresh investigators

Use the [frozen checkout](https://github.com/nazeeh111/Z-Factor/tree/33840228854896476c7f23a513e1ed351dedf01b) and the [registered order and dispatch](protocol.md). For example, with a Python environment containing NumPy and SciPy, run the following in the checkout.

```sh
out=$(mktemp -d)
python3 evaluation/astra/prepare.py "$out/01" ruler native
```

The command prints a new desk and waits. Give a fresh investigator only that desk and the dispatch. The first `./lab start` starts the clock. The controller closes on seal or timeout. Each subsequent assignment needs a new directory and a fresh context. Use the released replay on a copy of the new receipts. No model service is called by the grader or the staging script.

One draw per condition cannot establish a general improvement. These trials exercise short constructive search, with familiar published instances. They do not measure persistent reasoning, discovery priority, recovery across days, empirical confirmation or transfer to other providers.
