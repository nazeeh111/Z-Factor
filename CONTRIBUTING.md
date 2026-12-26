# Contribute an experiment

A particularly useful contribution is a result someone else can try to disprove. A failed transfer or a smaller example that exposes a checker bug is welcome.

1. State the question, the closest prior result and the exact difference you are testing. Link dated primary evidence. If a bound is conditional, give its assumptions.
2. Keep the smallest witness and a command to check it from a clean checkout. Include a plausible wrong answer that the checker must reject. Document runtime, seeds, dependencies, input provenance and sharing rights.
3. Separate development from confirmation. For agent comparisons, freeze all tasks and decision rules before assignment, use a strong native baseline and report every outcome. Include actual resource limits and what you could not measure.
4. Open a [pull request](https://github.com/nazeeh111/Z-Factor/compare) with the result and what would change your conclusion. For an incomplete result or a question, [open an issue](https://github.com/nazeeh111/Z-Factor/issues/new).

The [thermal example](examples/thermal/README.md) shows one search and an exact verifier. The [plug-in guide](examples/plug-in/README.md) explains how to supply a different model or checker. For empirical work, include uncertainty and independent holdout data where applicable. Label simulated observations. Leave out private inputs, tokens and model transcripts.

## Improve the five-level chain

Start from [the checked witness](examples/thermal/answer.json). Minimize the fastest-to-slowest rate ratio among all 20 directed transitions. Use the same five levels, temperature ratios 0.10 and 0.15, gain above 1.4% and both normalized residuals above 0.00119 on every triple. The energy levels and conductances may change.

For a candidate, submit the rational [certificate](examples/thermal/check.py) and [replay it](examples/thermal/README.md#replay-the-witness). The checker's acceptance threshold is 9,000. Compare the exact ratios separately to show that your candidate improves the published one. Keep enough information to regenerate your design. A proof that tightens the lower bound is also welcome.

## Framework changes

Keep the native workflow usable without dependencies or a specific provider. Prefer a focused correction with a regression test. Show where any new prompt, dependency or model call pays for itself. Preserve older checkpoints and recheck changed inputs before reuse.

From a full checkout on macOS or Linux with Python 3.11 or later, start with the affected test and the offline replay.

```sh
python3 -BS -m unittest discover -s tests -p test_explore.py
python3 -IBS evaluation/astra/replay.py
python3 -BS -m unittest discover -s tests -q
```

Some historical or formal replays use separate toolchains. See the [archive](evaluation/README.md) for their instructions. Keep original results and corrections distinguishable. Treat commands, model configurations and submitted programs as executable code and review them before use.
