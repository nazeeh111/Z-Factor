# Evaluation archive

A checked witness, an improvement over an earlier result and an advantage over another workflow are different claims. Each study below identifies its own inputs, budget and scoring rule. Early releases used the names X Factor and Project Z.

## Current release

- [Network lab](../examples/networks/README.md) · [Seven-link exclusion](frontiers/network-upgrade/README.md) · [All search counters](frontiers/network-upgrade/counts.txt) · [Unfiltered small-instance audit](frontiers/network-upgrade/audit.py)
- [Two materials campaigns](materials/README.md) · [Plan and controls](materials/plan.md) · [Results and order digests](materials/results.json) · [Replay all eight runs](materials/check.py)
- [Five-level chains with narrower rates](../examples/thermal/README.md#check-the-two-new-designs) · [Constructor](../examples/thermal/refine.py) · [Negative controls and exact inertia check](../tests/test_refinement.py)
- [Offline development example](../examples/mixtures/README.md) · [Planner assumptions](../docs/experiments.md) · [Research behind the design](../docs/discovery-research.md)

## Earlier agent and search studies

These results predate the batch planner. The technical report describes that earlier release.

- [Six construction problems with GPT-6.3 Astra](astra/README.md) · [Frozen protocol](astra/protocol.md) · [Why these benchmarks](astra/selection.md) · [Score the submissions](astra/replay.py)
- [Five-level thermal design](../examples/thermal/README.md) · [Rate-range theorem and counterexample](frontiers/rate-range/README.md) · [Exact check](frontiers/rate-range/verify.py)
- [Technical report](../paper/paper.pdf) · [Report sources](../paper/source.zip) · [Design decisions and recent research](../docs/discovery-research.md)

## Historical comparisons

The [earlier paper](reanalysis/paper/paper.pdf) and [source bundle](reanalysis/paper/source.zip) are preserved with the [reproduction instructions](reanalysis/paper/README.md). In [96 assignments on 12 corrected designs](reanalysis/README.md), every workflow reached the ceiling and native use had the shortest mean time to a verified result. All [48 follow-up assignments](reanalysis/components/README.md) also succeeded. These are diagnostic studies of a previous release on one model service.

| Workflow | Verified by 4 min | Mean first result | Elapsed per success |
|---|---:|---:|---:|
| Native | 24/24 | 86.71 s | 138.71 s |
| Previous release | 24/24 | 96.03 s | 163.79 s |
| Z Factor | 24/24 | 95.83 s | 168.26 s |
| AutoResearch | 24/24 | 121.83 s | 191.75 s |

Selective rechecking [saved CPU when one calculation changed](reanalysis/README.md#when-did-rechecking-pay) and cost more when four changed. A file cache was fastest in both settings. The [audit](reanalysis/audit.md) also demonstrates how changing a submission rule can reverse a ranking.

With a full checkout and Python 3.11+, run the historical replay offline.

```sh
python3 -IBS evaluation/reanalysis/report.py
python3 -IBS evaluation/reanalysis/components/replay.py
python3 -IBS evaluation/reanalysis/seven.py
```

## Evidence by question

| Question | How to check it |
| --- | --- |
| What changed after recalibration? | [Four workflows](reanalysis/README.md) each solved 24 of 24 finite designs. Native use reached the first verified result sooner on average. [Recheck earlier scoring and prior implications](reanalysis/audit.md). |
| What follows from earlier work? | [Replay the six 9-cube scores in a closed run](prior-credit/README.md) against both 255 and 247. [Read the later 244 deduction](frontiers/cube/review/literature-244.md) and [reproduce two searches for the 221 bound](frontiers/cube221/README.md). Recheck the independent [equal-layer calculation](frontiers/equal/review/REVIEW.md) for 220 and [unequal-layer calculation](frontiers/prefix/README.md) for 219. Both depend on earlier finite exclusions. |
| Can Z Factor detect a changed theorem? | [Eliahou criterion](frontiers/eliahou/README.md) proves an unbounded family in Lean, tries a stronger statement, changes the source and checks the effect on an existing run. An [extension with two integer calculations](frontiers/eliahou/adjacent/README.md) reaches a residue cutoff of 12. [A separate subdivision](frontiers/depth/README.md) covers every residue through depth 24. |
| Which open problems advanced? | [X-DiscoveryBench investigations](frontiers/README.md) include separate programs for the 9-cube and Ta32, and an independent thermodynamics calculation. |
| Does sharing less residual information improve image training? | [Five training comparisons and 48 sensitivity panels](into-the-unknown/README.md) separate a single-step guarantee from training loss, held-out reconstruction and CPU cost. |
| What did the harder open questions show? | [32 further investigations](frontiers/limits/README.md) produced a 30-replacement constraint, a sharp thermal-reversal criterion and a network upper bound. The experimental X Factor build qualified in 5/6, Native and AutoResearch in 6/6. Each field has two blind readings and a later challenge. |
| What came after those trials? | A [five-level thermal witness](frontiers/thermal-limits/README.md) meets both margins at a ratio excluded for four. Two searches support [an upper bound of 47 nodes](frontiers/network48/README.md) with four ports and three hops, conditional on the graph reductions. Both examples include independent checks and failures. |
| Did longer investigations yield more progress? | [The first 26 open investigations](frontiers/continuations/README.md) include a 10-minute cutoff and a 30-minute cutoff, blinded technical grading and executable checks. [32 follow-ups](frontiers/followups/README.md) add new questions in three disciplines, two blind assessments and a check against prior mathematics. |
| Did optimizing a training score help? | [30 trials with five methods](policies/README.md) compare three selection cutoffs against 48 unseen panels. [A separate audit](policies/review/POLICY_AUDIT.md) tests scoring errors, shared shortcuts and ranking instability. |
| Does a long chain still check? | [The 1,200-claim failure and four paired replays](lineage-cost/README.md) test stack depth, blocked descendants and the cost of unchanged evidence. |
| Can we find the right prior evidence? | [The first 105 questions](recall/README.md) exercise scope and privacy. [64 further questions](recall/transfer/README.md) reveal a loss against lexical ranking. A [development revision](recall/ranking/README.md) recovered more complete sets at a higher output cost. On [100 new questions](recall/continuity/README.md) it recovered 59 of 75 complete sets but returned unrelated records for every negative query. [Later development](recall/selection/README.md) recovered 14 of those 25 abstentions. On [120 fresh questions](recall/continuation/README.md), the new reader got just 4 exact sets and abstained correctly on 1 of 30 negatives. The [optional browser](recall/browse/README.md) let a reader inspect more alternatives under a measured token limit. |
| Does the investigator use the evidence correctly? | [96 timed sessions](recall/application/README.md) test 64 new questions in two orders. Five of six conditions got every answer and source set right. The one extra success with ranked access came at higher evidence cost than automatic suggestions. |
| Does literal search help when similar records compete? | [96 further investigations](recall/interference/README.md) compare identical rankings with and without word search, direct access and three earlier or external readers. [Opening a reference](recall/selection-cost/README.md) tests the cost of validating a selected record. |
| How much does a checkpoint cost? | [Four writers on 64 archived checkpoints and a long chain](checkpoint-cost/README.md) test size, CPU, memory and interruption behavior. |
| Does a host need the whole history again? | [Rebuild all 79 prompts from the design comparison](update-cost/README.md) and measure bytes, tokens and CPU. |
| Can a small change reverse an engineering decision? | [Image residual assignments](into-the-unknown/contacts/README.md) test actual weights, minimum support and the effect of counting reflected frequencies on a capacity decision. |
| What if two premises change together? | [Three interacting corrections](repair/README.md) track 60 findings across four input versions, with independent calculations, a missing file and an interrupted verifier. |
| How much belongs in one certificate? | [Three layouts and 54 corrections](granularity/README.md) compare check costs and quantify unrelated results withheld by one wrong value. |
| Does cheaper verification generalize? | [Three new calculations](repair-transfer/README.md) agreed on 240 values. Grouping by common inputs saved 93 of 174 checks. Single-result rechecks missed the byte target again. |
| What if we only need one answer today? | [72 rechecks](on-demand/README.md) reduced immediate checks and missed the output target. The reconciliation counts work left for later. |
| Is selective reuse worth its cost? | [Paired correction replay](retest/README.md) compares selective checks, complete rechecks and a fresh reconstruction. |
| What survives an interruption? | [X-HarnessBench version 1](replication/README.md) uses new investigators, changed scientific inputs and a separately registered fresh-start condition. |
| Does the faster registration improve research? | [X-HarnessBench confirmation](confirmation/README.md) reruns all 36 submitted solvers. The second study reached saturation. |
| Can a published method survive new inputs? | [All six matched workflows](paper-transfer/README.md) transferred six of six results on the original platform and four of six on Linux under exact replay. Native was fastest on average. |
| What does a ledger entry cost? | [Nine matched triples, twice](record-cost/README.md) compare a direct checker, one-command record and request plus submit. |
| Can a longer prompt substitute for exact comparison? | [Local inference ablation](decision-cost/README.md) reports 108 decisions, token counts and the first-option failure. A [further 288 choices](recall/transfer/decisions.md) include each option at every position. |

## Investigations to reproduce

| Question | What you can inspect |
| --- | --- |
| Which design maximizes the smaller of two determinants? | An optimal design, an exact upper bound that matches it, and the [optimality proof](constructive-search/design-proof.md). |
| Can the initially hotter state approach equilibrium sooner? | A three-state model, published parameters, an independent calculation and a [replication note](field-research/three-state-relaxation/README.md). |
| What would it take to improve the Ta32 schedule? | The posted incumbent, machine-order constraints, branching certificates and a [rebuildable paper](release-field/paper/README.md). |
| Which structure fits the instrument after an orientation correction? | The original and corrected solution sets, unresolved possibilities and a [measurement that distinguishes them](identifiability-audit/README.md#scientific-result). |
| How far must the Erdős–Straus search go on a finite prime domain? | Generators and an independent checker for the sharp shift of 107 on 179,468 primes in six residue classes below 100 million. [Finite-domain investigation](../examples/erdos-straus/README.md) |

## Comparisons

Each comparison documents its tasks, methods and observed outcomes. Timing, scientific correctness and recovery after an interruption are distinct measurements.

- **Search.** [Constructive design](constructive-search/README.md) · [Frontier placement](frontier-resource-trial/README.md) · [Experiment selection](experiment-selection/README.md) · [Open construction trials](discovery-and-transfer/README.md#x-discoverybench) · [Pinned baseline](discovery-and-transfer/baseline.json)
- **Bounds and witnesses.** [Words and packing](discovery-and-transfer/word-and-packing/README.md) · [Constant-weight codes](discovery-and-transfer/constant-weight/README.md) · [No-three-in-line](discovery-and-transfer/grid-75/README.md)
- **Correction and transfer.** [Changed signoff](amended-investigation/README.md) · [Two corrected models](new-field-trial/README.md) · [Conditional history](conditional-history/README.md) · [Diagnostic retrieval](research-followup/README.md) · [Inverse problems](discovery-and-transfer/inverse-problems/README.md)
- **Handoffs.** [Interrupted research](discovery-and-transfer/README.md#x-harnessbench) · [Calibration restart](restart-benchmark/README.md) · [Scheduling study](release-field/README.md) · [Matched release study](release-study/README.md)
- **Using the framework.** [Direct and recorded workflows](native-efficiency/README.md) · [Runtime measurements](performance/README.md) · [Context-size replay](journeys/observation_size.py)

[Evaluation criteria](../docs/research-criteria.md) · [Field investigations](field-research/README.md) · [Earlier studies and measurements](earlier-studies.md)
