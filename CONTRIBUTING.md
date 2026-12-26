# Contribute an experiment

A particularly useful contribution is a result someone else can try to disprove. A failed transfer or a smaller example that exposes a checker bug is welcome.

1. State the question, the closest prior result and the exact difference you are testing. Link dated primary evidence. If a bound is conditional, give its assumptions.
2. Keep the smallest witness and a command to check it from a clean checkout. Include a plausible wrong answer that the checker must reject. Document runtime, seeds, dependencies, input provenance and sharing rights.
3. Separate development from confirmation. For agent comparisons, freeze all tasks and decision rules before assignment, use a strong native baseline and report every outcome. Include actual resource limits and what you could not measure.
4. Open a [pull request](https://github.com/nazeeh111/Z-Factor/compare) with the result and what would change your conclusion. For an incomplete result or a question, [open an issue](https://github.com/nazeeh111/Z-Factor/issues/new).

The [thermal example](examples/thermal/README.md) shows one search and an exact verifier. The [plug-in guide](examples/plug-in/README.md) explains how to supply a different model or checker. For empirical work, include uncertainty and independent holdout data where applicable. Label simulated observations. Leave out private inputs, tokens and model transcripts.

## Build a better network

Can 42 nodes connect in at most three hops with only four ports each? [Replay the seed and one failed upgrade](examples/networks/README.md) and inspect the [seven-link exclusion](evaluation/frontiers/network-upgrade/README.md) before choosing a search space. A construction needs a full edge list. A nonexistence result needs an argument covering every case it claims to exclude. A new [problem folder](docs/problems.md) with a known answer, a near miss and an unresolved extension is also useful.

## Improve the five-level chain

[Try to beat 4,877.33 at fixed energies](examples/thermal/README.md#what-blocked-the-old-search) or **4,351.29** with new energies. Compare the exact ratios before claiming a gain. Both require a hot-to-cold amplitude gain of at least 0.01401 and both normalized residuals of at least 0.001192 on every triple. [Run the independent checks](examples/thermal/README.md#check-the-two-new-designs). A tighter lower bound would also advance the problem.

## Investigate a missed peak

The [materials replay](evaluation/materials/README.md) found eight standouts on one magnetic peak and five on another with a budget of 64 measurements. It still fell short on both gates. Try a different representation or allocation. Keep the same initial measurements, query budget, reserved designs and verifier. Treat these published scores as development evidence and look for a new test before making a transfer claim.

## Framework changes

Keep the native workflow usable without dependencies or a specific provider. Prefer a focused correction with a regression test. Show where any new prompt, dependency or model call pays for itself. Preserve older checkpoints and recheck changed inputs before reuse.

From a full checkout on macOS or Linux with Python 3.11 or later, start with the affected test and the offline replay.

```sh
./research --demo networks
./research --demo
python3 -BS -m unittest discover -s tests -p test_suggest.py
python3 -IBS evaluation/astra/replay.py
python3 -BS -m unittest discover -s tests -q
```

Some historical or formal replays use separate toolchains. See the [archive](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/README.md) for their instructions. Keep original results and corrections distinguishable. Treat commands, model configurations and submitted programs as executable code and review them before use.
