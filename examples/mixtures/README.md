# Which four mixtures would you test next?

This is a retrospective demonstration on I-Cheng Yeh’s [Concrete Slump Test](https://doi.org/10.24432/C5FG7D) from the UCI Machine Learning Repository (2007). The measurements are real. The order in which we reveal them is simulated. The data were used during development, so this is a worked example. No result here is a structural design recommendation.

Start in the checkout, release kit or installed engine directory. With Python 3.10 or later, run

```sh
./research --demo
```

The first six rows provide initial measurements. The objective is to maximize recorded 28-day compressive strength. Each of four rounds proposes four new rows before revealing their target values. The predictor sees seven composition features plus the measurements already revealed. Only after the last round does the demo compare its best observation with the maximum across all 103 rows.

## The fourth pick

<picture><source media="(max-width: 600px)" srcset="../../docs/media/mixtures-small.svg"><img width="960" src="../../docs/media/mixtures.svg" alt="All 97 estimates, the full retrospective outcomes and four selections including the highest measurement at rank 31."></picture>

The first batch is M094, M007, M053 and M049. By estimated strength, M049 ranks **31 of 97**. Its estimate is **35.13 MPa**. It differs enough from the measured and already selected mixtures to enter the batch. Its actual reading is **58.53 MPa**, the largest in the dataset.

| Policy | First batch containing M049 | Best after batch 1 | Best after batch 4 |
|---|---:|---:|---:|
| Highest predictions only | 4 | 42.08 MPa | 58.53 MPa |
| Fixed novelty weight | 3 | 52.65 MPa | 58.53 MPa |
| Budget for 16 measurements | 1 | 58.53 MPa | 58.53 MPa |

The starting rows and outcome matter. We used this dataset during development. For the separate predeclared comparison, see [both materials campaigns](../../evaluation/materials/README.md).

Open the [interactive replay](https://github.com/nazeeh111/Z-Factor/releases/download/v2026.12.26.1/z-factor-demo.html) in your browser, or build the file yourself. The HTML works offline with JavaScript enabled. Change the policy, inspect the estimates, reveal the measurements and save the current CSV. The file contains the recorded trajectories, so it is unsuitable for a blinded test.

```sh
./research --demo --exploration 0
./research --demo --exploration 1.6
out=$(mktemp -d)
./research --demo --html > "$out/replay.html"
echo "$out/replay.html"
```

## Inspect a decision

```sh
./research --demo --table 0 | ./research --suggest - --batch 4 --remaining 16
./research --demo --table 1 | ./research --suggest - --batch 4 --remaining 12
```

Use `--table 0` through `--table 4` to export any of the five states. Choose `--json` on the demo to see the complete trajectory. Try changing the remaining budget, or mark an unmeasured score `pending` to reserve that design. The planner only suggests rows. It cannot place an order or write a result.

## Source and rights

[measurements.csv](measurements.csv) adapts the [UCI dataset](https://archive.ics.uci.edu/dataset/182/concrete+slump+test) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The input quantities are kilograms per cubic meter. The outcome is in MPa. We retained all rows in source order, renamed columns, prefixed the row numbers with M and omitted the slump and flow outcomes. We kept the feature and strength values unchanged.

The original `slump_test.data` was read from [FrostBreakerFlow](https://github.com/grimmlab/FrostBreakerFlow/blob/main/datasets/concrete_slump/slump_test.data) and matched [a second copy](https://github.com/WantingTan/Concrete-Slump-Test-Data-Analysis/blob/master/slump_test.data) byte for byte. The Git blob ID is `20a101221b70394d7c55fb9cf755b9f88db4ee37`.
