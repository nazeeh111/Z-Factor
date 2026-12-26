# Choose the next experiment

Use `suggest` when you have a finite list of feasible designs, one numerical objective and a limited number of measurements. It recommends a batch and fits a predictor in memory. A simulation, a person or a lab supplies the observations.

If every design is cheap to score, [search directly](discovery.md#keep-useful-alternatives-in-python). To distinguish competing explanations, first ask which observation would make them disagree. An optimizer seeking a high response can miss that observation.

## First batch

Run these commands from the checkout or extracted kit. In an installed project the launcher is `./.z-factor/engine/research`.

```sh
./research --demo --table 0 | ./research --suggest - --batch 4 --remaining 16
```

The [concrete example](../examples/mixtures/README.md) starts with six results. The planner sees 97 untested mixtures and chooses M094, M007, M053 and M049. M049 ranks **31st** by predicted strength. Its high novelty makes it worth testing under this policy. Run `./research --demo` to see what happened, or compare the highest predictions alone with `./research --demo --exploration 0`.

## Bring a table

Save a UTF-8 CSV file as `experiments.csv`. Use a unique ID, one or more numeric inputs and a final column named `score`. IDs may contain internal spaces and quoted commas. Remove surrounding whitespace and control characters first. The reader rejects them to keep the join with your records exact. The example below illustrates the format.

```csv
id,speed,depth,score
A,30,2,7.1
B,40,3,pending
C,60,2,
D,40,4,8.3
E,30,3,
F,60,4,
```

```sh
./research --suggest experiments.csv --batch 2 --remaining 3
```

- A number, including zero, means measured. Leave the score empty for an eligible design. Mark work already committed as `pending`. The model keeps its estimate and discounts similar locations when choosing more experiments.
- `--batch` limits this proposal. `--remaining` counts **uncommitted** slots including this batch. In the example, if both recommendations are ordered, mark both pending and use `--remaining 1` next time. The existing order B was already accounted for. For a corrected reading, change the value on the same row and refit.
- Larger scores win. For energy, latency or another cost, pass `--minimize`. All rows should cost about the same to test. Split separate instruments or regimes when they require different models or allocations.
- Exclude infeasible rows and reserved evaluation cases. Features must be available **before** measurement. Numeric identifiers, acquisition order and downstream outcomes make misleading features. The planner scales each feature by its range. Columns that encode substantially the same thing can overweight that factor.

The planner never edits the file, reserves a design, launches a test or calls a model service. Keep a single source of truth for orders. Check pending work and the last external effect before retrying. Two independent callers can suggest the same design from the same snapshot.

## Use the result

The default response is one JSON object. A bad CSV exits with code 2 and writes a diagnostic to stderr. For a one-column CSV with a header, add `--ids`. Read it with a CSV parser to handle quoted IDs.

| Field | Interpretation |
|---|---|
| `input_sha256` | Digest of the exact input bytes. File input is read again before returning. If a table can change, compare the digest with the current version before acting. |
| `measured`, `pending`, `available` | Number of readings, outstanding rows and distinct eligible locations before this batch. Exact feature duplicates share a location. Already measured replicates all enter the fit. |
| `best` | Best observed ID and score in the requested direction, or `null` before the first reading. |
| `next` | Ordered picks. It may be short or empty when the budget or eligible pool runs out. |
| `prediction`, `prediction_rank` | Pre-batch estimate in score units and its rank among available locations, best first. Ties share a rank. With no observations the estimate is `null`. A flat or absent response has no rank. |
| `novelty` | Residual kernel standard deviation on a 0–1 scale after accounting for measured, pending and earlier selected locations. High values mean little nearby coverage under this model. |
| `exploration` | Effective weight on novelty. A choice made with zero weight uses predictions alone when the readings vary. |

### Python API

Copy [zfactor.py](../zfactor.py) alongside your script or import it from the checkout. The planner and [search helper](discovery.md) use only the standard library on Python 3.10+.

```python
from zfactor import suggest

space = {"A": [30, 2], "B": [40, 3], "C": [60, 2],
         "D": [40, 4], "E": [30, 3], "F": [60, 4]}
observed = {"A": 7.1, "D": 8.3}
plan = suggest(space, observed, pending=["B"], batch=2, remaining=3)
print(plan.ids)
print(plan.picks)
print(plan.predict([50, 3]))
```

Use `batch=0` to fit a predictor without selecting anything. A prediction takes the original feature units in column order. Keep the reference table stable between rounds. To save a fitted surface, serialize `dataclasses.asdict(plan.predict)` to JSON and reconstruct it with `zfactor.Surface(**saved)`. The surface includes scaled training locations and fitted weights. Treat it as research data.

## How the choice works

With no readings or reservations, the first pick is closest to the centroid of distinct designs. With no variation yet, the planner then spreads out by novelty. Otherwise it fits a [Matérn 3/2 kernel](https://gaussianprocess.org/gpml/chapters/RW4.pdf) to standardized measurements with 0.03 diagonal regularization. For d varying features, the distance is Euclidean distance times `sqrt(2/d)`. With at least four observations and nonzero variation, profile likelihood chooses a length from 0.08, 0.16, 0.32, 0.64 and 1.28. Earlier fits use 0.32.

At each pick, the score is the signed standardized estimate plus `exploration × novelty`. The next pick accounts for the previous location without fabricating a measurement. This adapts an idea from [batch Gaussian process optimization](https://www.jmlr.org/papers/v15/desautels14a.html). The schedule here is a heuristic. It has no regret or confidence guarantee.

| Batches still possible after this one, including a partial batch | 3 or more | 2 | 1 | 0 |
|---|---:|---:|---:|---:|
| Novelty weight with a declared budget | 2.4 | 1.6 | 0.8 | 0 |

Omitting the budget uses 1.6 throughout. An explicit `--exploration` overrides the schedule and keeps the cap. A flat response still uses coverage. Input order resolves numerical ties. Very close calls can change with floating-point arithmetic, so save the input, version, settings and returned IDs.

Dense matrix factorization is cubic in the number of readings. Projecting the candidate pool costs roughly one quadratic solve per candidate. Use small batches, tens to a few hundred observations and a screened pool. Prefer a domain model for strong physical structure, categorical variables, heteroscedastic errors or a very large search. The [materials replays](../evaluation/materials/README.md) show how selecting strong candidates can still leave a poor ranking on unseen designs. Reserve a separate test for the claim you intend to make.
