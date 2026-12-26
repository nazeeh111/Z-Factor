# When a search stalls

Which observation would make you abandon your favorite explanation? Sometimes the next experiment is a change of representation. Sometimes it is the cheapest way to show two apparent alternatives are the same.

| What keeps happening | Move worth trying | Test the transfer |
|---|---|---|
| Different searches reach the same result | Compare what the results **do** under transformations the problem permits. | A permutation can preserve an objective while changing which moves are nearby. [Three different paths to equivalent matrices](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/search-decisions/continuation/README.md#two-notions-of-distance) |
| Most candidates fail the same hard condition | Prescribe the observable you want and solve backwards for compatible inputs. | Recover the original equations and rule out a competing mode. [Constructing a relaxation mode](../evaluation/frontiers/thermal-limits/construction.md) |
| Improving one component spoils another | Vary something the successful measurement cannot see. | Check what else the change affects. An edge between equal mode values leaves that mode intact but can change its spectral order. [Rate range proof](../evaluation/frontiers/rate-range/README.md) |
| A candidate fits every observation | Find two incompatible explanations and design an observation on which they disagree. | Check whether the instrument actually resolves that difference. [Corrected orientation](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/identifiability-audit/README.md#scientific-result) |
| A record appears within reach | Translate the claim into a neighboring field's usual units and assumptions. | Apply the strongest prior bound before claiming an advance. [A shorter path already implied by a forest table](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/prior-credit/README.md) |

For a saved investigation, search permitted local results with `./research --recall RUN --find "shared condition"`. Reopen a lead with `--pick REF`. Check the missing hypothesis or counterexample before carrying a method across. Similar words alone are weak evidence.

## Keep useful alternatives in Python

When you can cheaply score a proposal, use `explore` from [zfactor.py](../zfactor.py). It runs **your** experiment locally. No service, installation or model calls. Put the checkout on the Python import path or copy that one file. Python 3.10+ suffices.

```python
from zfactor import explore

def change(x, other, rng):
    return [rng.choice([a, b]) + rng.choice([-1, 0, 1])
            for a, b in zip(x, other)]

def score(x):
    if min(x) < 0 or sum(x) > 10:
        return None
    return min(2*x[0], 3*x[1])

run = explore([1, 1], change, score, trials=100, seed=7,
              key=lambda x: 2*x[0] < 3*x[1])
print(run.best, run.score)
```

The two components share ten units. The key identifies which component limits throughput. A weaker design can supply a useful part to the better one. To score a cost, return its negative. For expensive solvers, make one proposal a whole local search.

- Start feasible. A finite integer or float competes for the maximum. Return `None` for infeasibility. Preserve the earliest tie.
- The pool retains up to `width=12` leaders, one per key. Without a key it groups by score. Prefer a meaningful invariant such as a failure pattern. Unique IDs just fill the pool with near copies.
- After a gain the leader goes first. With no gain, the first argument alternates between the leader and another retained candidate, chosen uniformly. With only one leader, both arguments are separate copies of it. `width=1` is a useful control.
- `run.leaders` is ordered best first. `run.last_gain` counts the proposal where the best score last improved, or zero for the initial witness. Use a specialized solver directly if this bookkeeping costs more than it saves.

For interruptions, pass `checkpoint="search.json", scope="throughput v1, budget 10"` and optionally `inputs=["calibration.csv"]`. Use a new path, one writer, small JSON witnesses and deterministic, side-effect-free callbacks. Each completed trial replaces the file atomically. The input files are hashed at each save, so use a small verified manifest for large datasets. Restart with the same settings and a **total** trial budget. Saved leaders are rescored first. A crash can repeat an in-flight trial. Use the supplied random generator and stable code for a repeatable continuation. Change the scope and file if units, constraints or scoring rules change. A checkpoint cannot detect undeclared changes that leave the saved scores unchanged.

This is exploratory work. Recheck the winning witness from original inputs with separate code. For a checked finding, put the witness in `certificate` and [register the result](../CLI.md#record-a-result-you-already-have). Keep estimates, optimality and novelty separate.
