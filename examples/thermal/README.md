# Can a thermal reversal survive a narrower range of rates?

A hotter preparation of a five-level Markov chain can have **less** of the slowest decaying mode than a colder one. Every three-level test pushes the other way. The [archived chain](../../evaluation/frontiers/thermal-limits/README.md) achieves this with an extreme range of transition rates. How much can that range shrink while the effect survives?

The old search held one conductance fixed. Freeing it cut the fastest-to-slowest rate ratio by **45.2% at exactly the same five energies**. Both the late-time gain and the smallest triplet margin rose slightly.

| Five-level design | Largest rate / smallest ↓ | Gain | Minimum margin |
|---|---:|---:|---:|
| Archived witness | 91,038.70 | 1.46686% | 0.00119955 |
| Change one edge | 17,068.05 | 1.46686% | 0.00119955 |
| Earlier search | 8,897.85 | 1.40004% | 0.00119133 |
| Free one conductance, keep those energies | **4,877.33** | 1.40100% | 0.00119200 |
| Also change the energies | **4,351.29** | 1.40100% | 0.00119200 |

These are explicit constructions in a mathematical model. The thresholds are development targets. Optimality and scientific priority remain open. The results describe late-time amplitudes in the model.

## Check the two new designs

From the checkout or offline kit on macOS or Linux with Python 3.10+, run

```sh
D=examples/thermal
out=$(mktemp -d)
python3 -IBS "$D/refine.py" | ./research --record - --goal-file "$D/refinement.txt" \
  --config "$D/refinement.json" --run "$out/run"
./research --export "$out/run" --attempt 1 --test-replay --out "$out/chains.zip"
```

Expect `verified` with ratios **4877.326968** and **4351.285700**. The export tests the checker in a detached folder. Share `chains.zip` with someone who wants to challenge the claim.

[The constructor](refine.py) computes both witnesses with rational arithmetic. [The checker](check_refinement.py) reads the [reference](answer.json), enforces the [new objective](refinement.txt) and sends all three chains through the separate [original checker](check.py). It verifies every eigenvector equation, separation of the slow mode, both residuals on ten triples, the two amplitudes and all twenty rates.

Run `python3 -BS -m unittest discover -s tests -p test_refinement.py` in a full checkout or kit. The [independent test](../../tests/test_refinement.py) counts the signs of the shifted operator's exact pivots. It also tries passing off the second design as the first, reusing the old design and reducing a mode coefficient from 0.25 to 0.2495. The last change improves the ratio to **4340.92** but lowers the worst triplet margin to **0.001026**. The checker rejects it.

## What blocked the old search?

The [earlier search](search.py) fixed the symmetric conductances $d_{23}=3$ and $d_{15}=1$. For bath weights $q_i$ and rates $a_{ij}=q_i d_{ij}$ into level $i$, two entries alone force

$$
\frac{\max a_{ij}}{\min a_{ij}} \ge \frac{a_{23}}{a_{51}}=\frac{3q_2}{q_5}.
$$

At the old witness's energies this lower bound is exactly its observed ratio, about **8,897.85**. More proposals with those energies and those two fixed conductances cannot improve it. The physical question allowed both conductances to vary.

We first relaxed the edge constraints in a numerical optimization. It suggested keeping equal upper mode values and making two small rates equal. That observation leads to two scalar linear equations. The following steps give the construction, without needing the optimizer.

1. Write the weights as $q=(1,r,s,p,t)$ and the slow observable as $f=(1,v,-a,-b,-b)$. Centering fixes $v=(-1+as+b(p+t))/r$. With the weights and $a$ fixed, both preparation amplitudes are affine in $b$. Solve for $b$ so the hot amplitude is $0.98599$ times the cold one.
2. Keep $d_{14}=d_{15}=1$ and set $d_{12}=t/r$. Then $a_{21}=a_{51}$. Let $m=0.001192$ and $D=d_{23}$. Choose $d_{24}=d_{25}=E=1/[r(1-m)]$ and $d_{34}=d_{35}=E+mrD/s$. This makes the low residual on levels 2, 3, 4 equal to $mrD$.
3. The upper equations now give the decay as an affine function of $D$. Solve the level 2 equation for $D$, then recover $d_{13}$ from level 3. Keep $d_{45}=10$. Check every requirement separately.

The fixed design uses $a=0.221$ and the original energy levels. The other uses $a=1/4$ and twentieth roots $(1,0.9999999,0.985,0.6773,0.6772)$. The first two energies are much closer together in this second construction. If energy spacing matters, use the fixed comparison.

## The earlier search

The earlier [objective](objective.txt) requires gain above 1.4%, margin above 0.00119 and ratio below 9,000. The earlier search reduced the original ratio by 90.23%, giving up some gain and margin.

## Replay the witness

Use the repository root and Python 3.10+ on macOS or Linux. The [certificate](answer.json) contains the exact numbers. No search, model or network access is needed.

```sh
D=examples/thermal
out=$(mktemp -d)
./research --record "$D/answer.json" --goal-file "$D/objective.txt" \
  --config "$D/project.json" --run "$out/run"
./research --export "$out/run" --attempt 1 --test-replay --out "$out/chain.zip"
```

Expect `verified` and a replay-tested archive containing a checker, the inputs and instructions. Review code before running an archive from another project. The [negative controls](../../tests/test_thermal.py) change an energy, an eigenvector entry, an edge or the requested objective. Two edge changes preserve the mode yet violate the scientific target.

## Why a single edge matters

Write $q_i=e^{-x_i}$ for the bath weights. The rate from level $j$ to $i$ is $q_i d_{ij}$ with positive symmetric conductance $d_{ij}$. Choose a slow observable $f$ with $f_4=f_5$. In the equation

$$
\sum_{j\ne i} q_j d_{ij}(f_i-f_j)=\lambda f_i,
$$

the edge joining 4 and 5 contributes zero. Reducing $d_{45}$ from $16/q_4$ to 10 leaves the eigenpair unchanged. Another mode could still become slower. The [checker](check.py) excludes this by a variational bound. On centered vectors with first component zero, the Rayleigh quotient is at least the smallest conductance among levels 2 through 5 times their total bath weight, plus the smallest conductance out of level 1. At most one independent centered mode can lie strictly below that threshold.

The checker uses rational arithmetic on twentieth roots of the weights. With $b(t)=\sum_i f_i q_i^t/\sum_i q_i^t$, the gain is $1-|b(0.10)/b(0.15)|$. This measures **late-time amplitude**. The checker also enforces both [original-rate residuals](../../evaluation/frontiers/thermal-limits/question.md) on each of ten triples. A large gain alone cannot certify this result.

## Repeat the search

```sh
D=examples/thermal
out=$(mktemp -d)
python3 -IBS examples/thermal/search.py > "$out/rebuilt.json"
./research --record "$out/rebuilt.json" --goal-file "$D/objective.txt" \
  --config "$D/project.json" --run "$out/rebuilt"
python3 -IBS examples/thermal/search.py --compare
```

[The proposal](search.py) mixes two candidate parameter vectors and perturbs a few coordinates. [Z Factor](../../docs/discovery.md) keeps up to twelve feasible designs distinguished by the third mode component rounded to bins of width 0.005. One call scores 5,000 proposals, plus the initial design. The search uses floating point. The [exact check](check.py) works from the resulting rational chain and never calls the search routine.

| Development seed | Only the best design | Up to twelve designs |
|---:|---:|---:|
| 0 | 9,881.91 | 9,471.01 |
| 1 | 9,412.14 | 8,897.85 |
| 2 | 11,017.72 | 12,661.87 |
| 3 | 11,382.86 | 9,317.29 |

These are search scores on the development machine, rounded to two decimals. The published example uses seed 1, the best of these runs. The larger pool lost on seed 2. Earlier exploratory runs imposing an energy span of six at hot ratio 0.10 failed to reach even 1% gain with margin 0.001. That is a search failure, not an impossibility result. None of these runs contributes to the [agent comparison](../../evaluation/astra/README.md).

## Pause and resume

Start with 200 proposals. Keep the search file and raise the **total** budget to 5,000 in a second process.

```sh
D=examples/thermal
out=$(mktemp -d)
python3 -IBS "$D/search.py" --trials 200 --checkpoint "$out/search.json"
python3 -IBS "$D/search.py" --trials 5000 --checkpoint "$out/search.json" > "$out/candidate.json"
./research --record "$out/candidate.json" --goal-file "$D/objective.txt" \
  --config "$D/project.json" --run "$out/continued"
```

A progress message reports the best rate ratio. The script emits a candidate only after its floating-point score crosses the threshold. The independent checker then decides the claim. The checkpoint stores up to twelve alternatives, rechecks their scores on restart and refuses a changed objective, verifier or search script. Use the same paths and Python environment. The search file is separate from the checked run.

In the release kit or a full checkout, `python3 -IBS evaluation/frontiers/rate-range/verify.py` reconstructs the first three designs using another elimination of the equations. The [follow-up proof](../../evaluation/frontiers/rate-range/README.md) explains why, as the level count grows, some exponential rate variation is unavoidable at a fixed positive margin.
