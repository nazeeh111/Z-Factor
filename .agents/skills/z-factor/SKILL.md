---
name: z-factor
description: Solve or investigate hard problems in mathematics, physics, engineering and science. Reproduce results, test conjectures, optimize designs, plan experiments or resume an open investigation.
---

# Z Factor

Use the researcher's tools and budget. Keep the original question in view. Find the strongest relevant result, check its assumptions and choose a test that could change your conclusion.

- **Reproduce or solve.** Run a known case and a plausible failure through the checker. For a trusted [problem folder](../../../docs/problems.md), start with `--native --problem DIR`. Submit a checkable witness or argument with `--submit`. Use `--record` for work already done.
- **Investigate.** Keep useful failures and competing [search directions](../../../docs/discovery.md). When approaches converge, test a restriction they share. Check that any method borrowed from earlier work still applies.
- **Choose experiments.** For a finite table, [suggest a batch](../../../docs/experiments.md) with `--suggest TABLE --batch N --remaining K`. Mark outstanding tests `pending`. Count only uncommitted slots in K.
- **Continue.** Inspect `--progress RUN` and the last external effect before `--resume RUN`. Use `--attempt N` with progress to recover a certificate. Trace and retest affected claims after corrections.

Check the strongest result independently. Report its scope, replay command and remaining gap. Run the [launcher](../../../research) from the researcher's project. [CLI reference](../../../CLI.md)
