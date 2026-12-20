# Research after a calibration change

**Each workflow reached the exact result in 24 of 24 attempts.** The corrected release took 9.12 seconds longer than native use on average to save the first verified answer. The difference in closing success was zero on every case. This test reached its ceiling. It cannot establish equivalence or a scientific advantage.

[Protocol before the draw](https://github.com/nazeeh111/Z-Factor/commit/7984d579aec01171179b3e4a3374a9993315166a) · [Commitments before assignment](https://github.com/nazeeh111/Z-Factor/commit/665b578cda55cbfc88dd0db19153e94dc5d4a7aa) · [Historical audit](audit.md) · [Replay instructions](#reproduce-the-comparison)

The lab had an earlier optimum and new measurements. Each investigator had to check which conclusions still held and find a six-item design with the largest guaranteed score after the loss of any two items. Replacements could depend on the loss. We tested spanning trees, optical design and directed flow, with four or twelve calibration changes. Each of 12 private cases was assigned twice in all four workflows. The [mathematical controls](structural.py) check that the budget admits recovery. Recognizing a change or repeating an old optimum could not suffice.

## What was measured

Each session used the same inherited Codex settings and 720 seconds of elapsed time with 45 seconds of child CPU. Native and AutoResearch openings recomputed all measurements directly. Both releases rechecked affected measurements on an earlier ledger. Everyone received the same current limits. This tests the assigned workflow including startup, access and instructions. All 96 deliveries passed both exact witness checks. Each included the canonical optimum, tie count and ordered repair profile. First hits ranged from 35.91 to 208.11 seconds.

| Workflow | By 4 min | By 12 min | Complete at close | Mean first hit (s) | Wall per success (s) | CPU per success (s) |
|---|---:|---:|---:|---:|---:|---:|
| Native | 24 | 24 | 24 | 86.71 | 138.71 | 1.62 |
| Previous release | 24 | 24 | 24 | 96.03 | 163.79 | 3.12 |
| Corrected release | 24 | 24 | 24 | 95.83 | 168.26 | 3.26 |
| AutoResearch | 24 | 24 | 24 | 121.83 | 191.75 | 1.65 |

All 24 matched comparisons of the corrected release against native use tied. Each of 4,096 case-level sign changes matched the observed absolute contrast, giving a two-sided probability of 1. Omitting any field leaves the contrast at zero.

In a separate sensitivity calculation, suppose similar new case blocks were independent with probabilities $p_i$ of any disagreement between these workflows in two repeats. The probability of zero disagreements is $\prod_i(1-p_i)\le(1-\bar p)^{12}$. A one-sided 95% upper limit for the average probability is then $1-0.05^{1/12}=0.221$. Shared host conditions weaken that assumption. This is no bound on the probability of an open discovery.

The corrected release reached the first hit sooner in 5 pairs and later in 19. It closed sooner in 2 and used less CPU in 1. The opening accounted for 1.55 of the 1.64 extra CPU seconds per attempt. All 24 paired CPU comparisons of the opening favored native use. Mean first-hit differences ranged from −23.13 to +41.77 seconds across cases. These are descriptive comparisons.

### How does the apparent ranking change during a run?

The four- and twelve-minute observations were registered. The first three whole minutes below are a **post-run sensitivity analysis**. Participants had been given twelve minutes. We checked that none of their first successes was subsequently lost. These are progress curves for the original windows. Announcing a different deadline could change the work.

| Workflow | 60 s | 120 s | 180 s | 240 s | Mean child CPU to first hit (s) |
|---|---:|---:|---:|---:|---:|
| Native | 11 | 17 | 24 | 24 | 1.0526 |
| Previous release | 5 | 16 | 23 | 24 | 2.4018 |
| Corrected release | 2 | 19 | 22 | 24 | 2.3431 |
| AutoResearch | 0 | 15 | 22 | 24 | 1.2286 |

Quoting just the two-minute observation would make the corrected release look best. Native was ahead at one and three minutes and used less CPU through the first verified save. The [reporting script](report.py) reconstructs every column.

### Reliability and effort

| Workflow | Commands | Failed | Refresh CPU (s) | Refresh wall (s) | Setup CPU (s) | Setup wall (s) | Instruction tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| Native | 79 | 1 | 4.74 | 71.20 | 1.40 | 7.54 | 20,480 |
| Previous release | 90 | 0 | 41.59 | 493.33 | 3.55 | 16.71 | 24,920 |
| Corrected release | 93 | 0 | 41.99 | 508.54 | 3.43 | 17.38 | 24,920 |
| AutoResearch | 129 | 0 | 7.09 | 108.71 | 6.30 | 29.34 | 120,416 |

Totals include all 24 attempts per method. All openings returned the expected measurement set. All AutoResearch desks recorded a loop log. Neither observation establishes complete adherence. One native command exited with code 1 after saving a correct result. Our protocol measures saved answers. Requiring exit code zero changes mean native first-hit time to 88.84 seconds and leaves both cutoff scores unchanged. We replaced no participant, gave no coaching and used no human grading. An AI coordinator dispatched each assignment and supervised collection. Human direction included the research objective and publication scope. Human hours outside the trials were unmetered.

Token counts use tiktoken 0.12.0 with o200k_base on the required method and question text including prescribed skill files. They omit transcripts, output, reasoning and other file reads. We could not observe the exact backend checkpoint, inference compute, provider tokens or charges. Wall time counts from opening through delivery, even after a first hit. CPU covers child commands and descendants, excluding model work, ordinary shell edits, other Git activity and external grading. Cold registration across the 12 earlier studies used 31.81 CPU and 282.93 elapsed seconds, shared across trials and reported separately. Private regrading used 31.50 CPU and 882.23 elapsed seconds.

The sessions ran on a shared arm64 Mac with Python 3.14.7 under substantial competing load. [Relative starts](operations.json) and closures span 7,819.51 seconds. All 24 groups had four windows open together. Within-group start spreads ranged from 30.61 to 161.79 seconds. The corrected release opened before native use in 16 pairs, with a mean first-hit delay of 13.87 seconds. It opened later in eight, with a mean difference of −0.37 seconds. These post-run checks cannot identify a causal effect of start order. Command wall clocks begin just before recording a launch. In 30 commands the recorded wall duration exceeded the event interval by up to 0.633 seconds. Eligibility uses snapshot and event clocks.

### Evidence checks

The [controller audit](operations.py) checked separate desk, home and scratch directories and matched the 25 shared files in each group. All 96 solver files had distinct exact hashes. A post-run scan of 161 participant Python files at desk roots found none of the specified cross-desk, clock, execution or network indicators. This scan cannot see every shell read or detect all copying.

The [receipt checks](integrity.py) reject malformed examples including a missing closing snapshot, repeated finish, unsupported attainment and unknown fields. These checks followed independent review of the record format. All 487 original observations passed without changing a grade. The checks establish internal consistency. Public replay still depends on the private measurements.

The [earlier archive](audit.md) shows why the distinctions matter. Requiring confirmed delivery reverses one historical comparison. In another experiment a published classification already implied a ceiling of 247 on the binary 9-cube. All six improvements against the obsolete 255 reference get zero discovery credit. This benchmark measures exact reanalysis, without any claim that the computed optima are new research discoveries.

## Reproduce the comparison

Use Python 3.11 or later from a full checkout. The main replay needs only the standard library. It runs offline, makes no model calls, and checks that all four methods occur in the registered order on every matched case.

```sh
python3 -IBS evaluation/reanalysis/report.py
python3 -IBS evaluation/reanalysis/analysis.py
python3 -IBS evaluation/reanalysis/operations.py
```

The first command prints the outcome and cost tables and the refresh sensitivity calculation. The second rebuilds [all registered comparisons](results.json), checks them against the saved numbers and prints the result. The third audits start times. Replay reconstructs scores from the [original masked targets](lock.json) and [96 compressed receipts](receipts.jsonl.gz). The [question](question.md), [method instructions](stage.py), [clock](lab.py), [grading rules](scoring.py) and [analysis](analysis.py) are public.

An [independent reconstruction](crosscheck.py) reads only the pinned records, without importing the scorer or the results. A separate model context wrote it with the outcomes withheld. It reproduced the comparison, including 367 fully correct saves and 120 witness-only saves. Run `python3 -IBS evaluation/reanalysis/crosscheck.py` for timing and order checks specific to this release.

### What the masked records establish

Each case has its own secret salt. Each submitted field is represented by a SHA-256 digest over that salt and the canonical JSON for the field name and value. The pretrial targets use the same format. Different JSON types remain distinct. The record also carries the private graders' masked value and repair profile for the proposed design. Matching the optimum alone is insufficient. A reader can check whether the stated value agrees both with the target and with the independently computed result for the submitted design.

The open replay reconstructs those comparisons, command timing, failures, the last eligible answer at each cutoff, first time to verified evidence and the paired test. It relies on the private checks for the scientific meaning of a hidden design. It cannot independently recover the secret inputs or infer all activity on the host. We withhold exact case rows, original submissions, masking keys and investigator working files. The [public examples](examples.jsonl) use separate seeds. Each exposes the exact numbers and the code needed to regenerate them.

### Recompute public examples from raw input

```sh
python3 -BS evaluation/reanalysis/test_reader.py
python3 -IBS evaluation/reanalysis/test_protocol.py
python3 -IBS evaluation/reanalysis/structural.py
python3 -IBS evaluation/reanalysis/controls.py | cmp - evaluation/reanalysis/examples.jsonl
python3 -IBS evaluation/reanalysis/archive.py
```

The [first solver](cases.py) enumerates replacements. The [second implementation](reader.py) uses a [separate method for each objective](READER.md) and searches ranked bitsets for the best legal repair. The controls compare every answer field and challenge the grader with wrong designs, borrowed optima and malformed submissions. The [historical audit](audit.md) rechecks a different set of 32 previous investigations. No prior result enters this trial count.

## A public design where reserve choice matters

For the twelve-change tree example [two failures require seven standby options](seven.md) to guarantee 600 spanning trees. Naming three in advance drops the best guarantee to 591. Run `python3 -IBS evaluation/reanalysis/seven.py` for an independent enumeration using only the 14 eligible rows. This consequence of the [harder task](components/question.md) was worked out during review, outside the agent trials.

## When did rechecking pay?

The separate [scripted comparison](refresh/protocol.md) executed 32 updates on six public designs in four rotating orders. Every method produced the same six independently checked results in each block. No models ran. Median CPU seconds were as follows.

| Changed designs | Recompute all | Simple digest cache | Selective retest | Full retest |
|---|---:|---:|---:|---:|
| 1 of 6 | 0.880 | 0.215 | 0.510 | 1.975 |
| 4 of 6 | 0.885 | 0.625 | 1.425 | 2.000 |

Against direct recomputation, selective retest saved CPU in every one-change block and lost in every four-change block. Median differences within blocks were +0.370 and −0.565 seconds saved. A simple cache of declared files and code was cheapest in all eight blocks. It handles this flat dependency structure. The full harness also records prerequisites and withdrawals.

The [log](refresh/timings.jsonl) includes setup and four blocks per load. Baseline cache creation cost 0.99 CPU seconds, registration cost 2.02, and independent calculation of both sets of targets cost 11.87. Timing included both controller and waited-for child CPU. The protocol described a child-only measurement and a separate directory per checker. Each checker actually read one case in a directory containing all six inputs and earlier records. Revised targets remained with the controller. No filesystem restriction prevented access to earlier answers. Wall times varied under contention. With four changes, selective retest finished earlier in three blocks even though its median elapsed time across blocks was higher.

The first controller logged expected digests and comparison outcomes. An independent review reconstructed every target and found four ways a changed copy of the log could pass its original summary check. Malformed replies could also fail before a row was saved. No such discrepancy was found among the 35 recorded rows. We preserved the original file, added [regression tests](refresh/test_log.py) and [ran all blocks again](refresh/repeated.jsonl) with the observed output digests retained. All 32 new comparisons agreed with their targets. The median paired CPU saving against recomputation was 0.365 seconds for one change and a loss of 0.455 for four. This is a rerun of the same inputs after review.

```sh
python3 -IBS evaluation/reanalysis/refresh/paired.py
python3 -IBS evaluation/reanalysis/refresh/paired.py evaluation/reanalysis/refresh/repeated.jsonl
python3 -IBS evaluation/reanalysis/refresh/compare.py new-timings.jsonl
```

The first two commands rebuild target hashes and compare saved times. The last times a new run in a fresh file from a full Git checkout. The agents' much cheaper median-reading task has a different cost model. [The declared sensitivity calculation](audit.md#additional-diagnostics-declared-before-participant-assignment) puts the warm break-even cost of additional work at 0.065 CPU seconds per record for four edits and 0.367 for twelve. Charging fixed registration overhead to one update raises those estimates to 0.254 and 0.809. This assumes both methods have already paid for the initial measurements. If selective rechecking alone must also pay the extra measurement cost on all 18 original items, one update cannot recover that cost at either change count. See [the paper, section 7](../../paper/paper.pdf) for both models.

## Open an unsealed example

This creates a fresh desk for an optical design and populates its earlier measurement run. Choose an empty parent and run the commands from the repository root. The registered methods require Git history through the pinned releases.

```sh
work="$(mktemp -d)"
python3 -IBS evaluation/reanalysis/stage.py --example "$work/example" --method current --family optics --changed 4
cd "$work/example/desk"
python3 -BS lab.py start
python3 -BS lab.py check
```

Save your own program as `solve.py` and run it with `python3 -BS lab.py run solve.py`. Save the answer as `answer.json` and finish with `python3 -BS lab.py finish`. Use a new desk for each method. For the AutoResearch arm supply `--method auto --alternative /path/to/checkout` with the [pinned repository](../discovery-and-transfer/baseline.json). The staging code checks the hashes of its method files.

For an entirely new cohort, see [the prospective protocol](protocol.md). The controller generates a private seed with `freeze.py STORE`. Release only the generated `lock.json` before sending [the launch request](launch.txt) to new investigators. The command `freeze.py STORE --stage 1 24 --alternative CHECKOUT` builds the desks. Keep the store outside participant access. After all windows close, `collect.py STORE NEW.jsonl` reruns both scientific checks and produces the masked observations. Review the receipts before sharing them. A newly drawn cohort will have different commitments. Do not substitute it for the published files.
