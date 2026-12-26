# Z Factor for autonomous scientific discovery

A research software report on search, verification and the rate range needed for thermal reversal.

[Read the PDF](paper.pdf) · [Download the LaTeX bundle](source.zip) · [Browse the source](main.tex) · [Earlier paper on corrected evidence](../evaluation/reanalysis/paper/README.md)

The report separates a **mathematical result** from a **workflow comparison**. The [five-level witness](../examples/thermal/README.md) and the [rate-range argument](../evaluation/frontiers/rate-range/README.md) establish different kinds of evidence. The [Astra comparison](../evaluation/astra/README.md) records what each agent delivered on six public constructions. No part of the thermal work enters the benchmark score.

This is an AI-assisted repository preprint. The proof received a fresh model review and finite checks. External peer review and publication priority remain unestablished.

## Check the calculations

From a full checkout with Python 3.11 or later, run

```sh
python3 -IBS evaluation/frontiers/rate-range/verify.py
python3 -IBS evaluation/astra/replay.py
python3 -IBS paper/derived.py
```

The last command regenerates the data for both tables and the plot in memory, then compares it with the bundled sources. Use `--write` to update those files after a reviewed correction. The reported gain, rate ratio and margins are rounded only for display. The [study instructions](../evaluation/astra/README.md) include a second check against the upstream implementations.

## Build the paper

Extract the source bundle and run pdfLaTeX twice on `main.tex`, or run `tectonic main.tex`. All tables, drawing instructions and bibliography entries are included. A fresh TeX installation may need to download its standard packages.

To rebuild from a checkout using the project packager, run

```sh
out=$(mktemp -d)
python3 -IBS integrations/paper.py paper/main.tex --engine tectonic --out "$out/build"
```

The packager compiles again from a clean extraction. The released PDF uses Tectonic 0.17.0 and the v33 bundle. The [Linux check](../.github/workflows/check.yml) also compiles via pdfLaTeX and compares the contents of both source archives to the tracked files. Font metrics and metadata may differ between engines.
