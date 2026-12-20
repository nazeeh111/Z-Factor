# Do the instructions or the opening recheck save time?

**Displaying the instructions did not produce the predicted saving.** Displaying the text added 3.28 seconds to the mean time to a first verified result in this sample. Four case averages favored display and eight favored omission. The registered two-sided reference probability was 2,090/4,096, or 0.510. Every participant delivered a complete result. This experiment cannot separate the workflows by the number of successes.

[Question](question.md) · [Protocol](protocol.md) · [Inputs and allocation commitments](lock.json) · [All results](results.json) · [Offline replay](#replay-from-a-checkout)

## A decision before a loss

A lab selects six items. It must name three standby items in advance. After observing a loss of any two selected items, it may use two standbys for the repair. A successful investigator must recover what the earlier measurements imply after recalibration, give the exact best guarantee and exhibit an attaining design. Completeness also requires the exact number of maximizing design and standby pairs, the first such pair and all 15 repair payoffs. The [public tree example](../seven.md) shows why preselecting reserves can cost performance.

The first experiment reached its ceiling. This follow-up uses different inputs and a four-minute deadline. All 48 sessions had the same model selection, data, engine, earlier ledger, 45 child CPU seconds and freedom to choose methods. In each of twelve new cases we crossed two opening operations with two display conditions. We varied whether the short skill appeared alongside the question. Every desk contained the same skill file. The experiment measures display, including an extra 141 supplied tokens, and cannot establish who read or followed any advice.

| Cell | Opening | Display | Complete | First hit (s) | Elapsed per success (s) | CPU per success (s) |
|---|---|---|---:|---:|---:|---:|
| D | Direct | No | 12/12 | 114.75 | 151.48 | 1.05 |
| DS | Direct | Yes | 12/12 | 111.98 | 154.64 | 0.90 |
| R | Selective retest | No | 12/12 | 99.95 | 127.39 | 2.06 |
| RS | Selective retest | Yes | 12/12 | 109.27 | 143.81 | 2.12 |

Time to first success stops at the earliest saved answer that passed the checks, capped at 240 seconds for non-hits. The primary statistic averages the saving from display across both openings within each case. Case-level savings ranged from −29.42 to +23.94 seconds. Omitting flow, optics or trees gives −6.05, −1.14 or −2.63 seconds. We exchanged display labels jointly for both opening modes within each case. The test assumes exchangeability and no interference. Failure to reject does not establish equivalence.

The descriptive comparison of openings favors selective rechecking on mean first-hit time, 104.61 versus 113.36 seconds. It used 2.09 versus 0.97 child CPU seconds per result. The retest operation itself took 24.89 elapsed seconds on average versus 3.05 for direct calculation. The earlier first hits arose in the remainder of the window. The difference in display savings between openings was −12.09 seconds. We make no separate significance claims for those contrasts. Both procedures had the engine and earlier ledger available, so this is not a comparison with native use.

## Delivery and effort

No investigator was replaced or coached. The 141 metered commands included no unsuccessful exits. All 48 openings refreshed the expected measurements. All slots closed with correct answers, with no unsupported closing claim or lost hit. No human grading was needed. The AI coordinator performed the 48 launches. Human time outside these trials was not logged.

| Cell | Commands | Charged wall (s) | Charged CPU (s) | Opening wall (s) | Opening CPU (s) | Assigned tokens |
|---|---:|---:|---:|---:|---:|---:|
| D | 33 | 1,817.72 | 12.57 | 38.45 | 2.33 | 10,480 |
| DS | 35 | 1,855.68 | 10.78 | 34.75 | 2.23 | 12,172 |
| R | 36 | 1,528.71 | 24.77 | 297.86 | 19.71 | 10,480 |
| RS | 37 | 1,725.75 | 25.39 | 299.42 | 19.66 | 12,172 |

Cold registration used 34.14 CPU seconds and 398.20 elapsed seconds. Desk setup used 6.39 and 57.41 respectively. The first grading process stopped after five cases without producing the receipt file. We retained the log and reran the same grader on the same closed records. The completed pass took 17.89 CPU seconds and 277.08 elapsed seconds. CPU for the interrupted pass is unknown. Assigned text counts use o200k_base. They exclude other input, outputs, reasoning and model costs.

The campaign spanned 3,882.15 seconds. [Relative starts](operations.json) within a quartet were separated by 61.18 to 170.62 seconds, with a median spread of 93.37. Four sessions were active together in every quartet. Median four-way overlap was 46.00 seconds. Scheduling and service latency may have influenced small time differences. A file audit confirmed matched inputs per quartet, separate working directories and 48 distinct solver files. No exact solver file repeated from the original experiment. The specified cross-desk and network indicators were absent from the 51 participant Python files scanned. We could not audit every shell read.

## Replay from a checkout

Use Python 3.11 or later. These commands require no network, agent or service key.

```sh
D=evaluation/reanalysis/components
python3 -IBS "$D/replay.py"
python3 -IBS "$D/crosscheck.py"
python3 -IBS evaluation/reanalysis/operations.py --components
python3 -IBS "$D/test_deadline.py"
python3 -IBS "$D/test_oracle.py"
python3 -IBS "$D/controls.py" | cmp - "$D/examples.jsonl"
```

The first command recomputes [the comparison](results.json) from [masked submissions](receipts.jsonl.gz) and [precommitted targets](lock.json). Each target and submitted field has a case-specific mask. Replay checks equality, command timing, budgets, losses after first success and the paired test. Private graders calculated the attainable value and repair payoffs for each witness. A reader cannot reconstruct those hidden scientific calculations from the masked records alone. The [second command](crosscheck.py) is an independent reconstruction from the three pinned data files, written by a separate model context with the results withheld. It recovers all 48 scores. Its clock check found that 23 command wall durations exceeded the corresponding event interval by up to 0.493 seconds. Command timing starts before recording the launch. Eligibility uses event and snapshot clocks. All durations fit between the preceding observation or opening and the recorded exit, without affecting any endpoint. The last command repeats the two calculations on separate public examples.

Use a full Git checkout to run `python3 -IBS "$D/rehearse.py"`. It starts all four variants on an unscored public case, compares starting views and grading, and checks which measurements each variant recomputed.

## Design and release order

1. The [earlier comparison](https://github.com/nazeeh111/Z-Factor/commit/dbfab26152dbe170d8ae0763af12f5782dfe9285) motivated the additional standby constraint and shorter deadline.
2. We [published this protocol and code](https://github.com/nazeeh111/Z-Factor/commit/bcf03e4b330df10c4e610d1f54c177a082e922fa). Launching the controller under isolated Python failed before creating a study directory or seed. A [one-line import fix and CI check](https://github.com/nazeeh111/Z-Factor/commit/eb37ed303a29fe40490aa4e2bd3844b7329cd884) preceded the draw.
3. We drew a new private seed once and confirmed agreement between [direct enumeration](standby.py) and [threshold feasibility](oracle.py). No input digest repeated across the two studies.
4. The [published roster and targets](https://github.com/nazeeh111/Z-Factor/commit/e95d1cf7bf1997430e21b78e539f72f8f2784d07) preceded the first assignment. We checked only procedural status until the last quartet finished.

## Repeating the experiment with new data

Use a new checkout and an empty private controller directory. From the repository root run `python3 -IBS evaluation/reanalysis/components/experiment.py STORE`, replacing `STORE` with that directory. The program rejects reuse of the original comparison's seed and exact input repeats from that comparison. Also check the new inputs against this follow-up before making a new blind claim.

Publish only the new `lock.json` in place of this cohort's lock in the separate checkout before dispatch. Invoke the same program with `STORE --stage` and give each investigator only its assigned desk, following the [registered instructions](protocol.md). Keep the controller, secret seed, raw answers and all other desks out of reach. Do not pair earlier receipts with a new lock.

When all windows have ended, invoke the program with `STORE --collect NEW.jsonl`. Without tiktoken it will omit prompt token counts. Review controller errors, retain every slot and inspect the masked export before sharing. Use a separate directory for new results. The new draw evaluates the method again on different data.
