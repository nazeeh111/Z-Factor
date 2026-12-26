---
name: z-factor
description: Investigate an open scientific question, plan experiments from partial data, verify a result or resume research.
---

# Z Factor

Use the researcher's tools and judgment. Identify the claim, its strongest known baseline and a test that could change the conclusion. Keep the best witness even when the question remains open.

- For a table of feasible designs with costly measurements, [suggest a batch](../../../docs/experiments.md) with `research --suggest TABLE --batch N --remaining K`. Mark outstanding tests `pending` and count only uncommitted slots in K. A suggestion never authorizes an order.
- For a cheap scorer, [explore](../../../docs/discovery.md) can retain competing designs. When attempts converge, find a restriction they share. Test what changes if you release it.
- For a continuing investigation, inspect `--progress` and the last external effect before resuming. Use `--native` and `--submit` for a new run, or `--record` for an existing result. Register decisive inputs. Trace and retest affected claims after corrections.

Challenge the result independently. Report the exact scope, replay command and remaining gap. Run the [launcher](../../../research) from the researcher's project. [CLI reference](../../../CLI.md)
