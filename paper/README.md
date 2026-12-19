# When does a research harness help after the evidence changes?

**Nazeeh Abdul-Hadi**

[Read the PDF](paper.pdf) · [Download the LaTeX source](source.zip) · [Main file](main.tex) · [Research evidence](../evaluation/reanalysis/README.md)

This preprint reports two prospective experiments. The [first comparison](../evaluation/reanalysis/README.md) measured four workflows across 96 assignments. The [follow-up](../evaluation/reanalysis/components/README.md) separated the effects of displaying instructions and rechecking a ledger across 48 new assignments. The paper also audits earlier work, gives a [worked example with seven reserves](../evaluation/reanalysis/seven.md) and tests when selective rechecking saves CPU.

Both experiments reached the ceiling for closing success. The four-workflow comparison favored native use on mean time to first verified evidence. The measured advantages for selective rechecking were conditional on the cost and number of updates. No finding establishes general leadership or discovery priority. This is a repository release. It has not been submitted to arXiv or peer reviewed.

## Reproduce the comparisons

Use a full checkout and Python 3.11 or later. Run from the repository root.

```sh
python3 -IBS evaluation/reanalysis/report.py
python3 -IBS evaluation/reanalysis/components/replay.py
python3 -IBS evaluation/reanalysis/crosscheck.py
python3 -IBS evaluation/reanalysis/components/crosscheck.py
python3 -IBS paper/derived.py
```

The first two commands recompute the main measurements from [the evidence release](https://github.com/nazeeh111/Z-Factor/commit/6f318b676a0a1c044004230e3fb7ee3967755dd8). The next two repeat the key calculations with separately written verifiers that do not import the scoring code. The last checks the generated tables and figure. Run it with `--write` to regenerate those two files. All five commands run offline with the Python standard library.

The hidden tasks, raw answers and masking keys remain private. Public replay relies on the controller for the scientific meaning of the hidden inputs and witness values. The [public examples](../evaluation/reanalysis/README.md#recompute-public-examples-from-raw-input) let you check both scientific implementations on separate inputs. The archive includes failed commands, timing caveats, registration costs and limits on what can be measured.

## Resource accounting

The timing tables count every assignment, including all commands before a correct answer and the work after it. Additional verification is separate. A second complete regrade of the first comparison used 30.75 CPU and 906.49 elapsed seconds and gave the same 96 records byte for byte. In the follow-up, the first grading process stopped after five cases. The original investigator files and assignment order were preserved. The completed regrade used 17.89 CPU and 277.08 elapsed seconds. We cannot reconstruct the interrupted pass's CPU, total inference costs or human hours from the available records.

## Compile from the bundle

Extract `source.zip` to an empty directory. Run pdfLaTeX twice on `main.tex`, or use Tectonic. All figures and bibliography entries are in the TeX sources. TeX Live with the base and recommended LaTeX packages suffices. No shell escape or external data files are required.

To build the same delivery from a checkout, run

```sh
out="$(mktemp -d)"
python3 -IBS integrations/paper.py paper/main.tex --engine pdflatex --out "$out/build"
```

The packager compiles a fresh extraction and writes `paper.pdf` and `source.zip` to the new build directory. The repository PDF used Tectonic 0.17.0 with its v33 default bundle. To reproduce its timestamp, set `SOURCE_DATE_EPOCH=946684800` when compiling `main.tex` directly with the same Tectonic version and bundle. In a second extraction, that build reproduced the PDF byte for byte. Font metrics, line breaks and PDF metadata can vary between engines. The [checks](../.github/workflows/check.yml) compare each archived TeX file with the released source and exercise pdfLaTeX.
