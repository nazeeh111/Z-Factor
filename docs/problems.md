# Give an agent a hard problem

Start with a question and the tools you already trust. A proof assistant, a simulator and a lab instrument call for different kinds of evidence. Your agent can choose the method and revise it as it learns.

- **Known result.** Rebuild the answer from the inputs. Check a plausible wrong answer too. If both pass, fix the test before drawing conclusions.
- **Open question.** State the strongest existing result and what would count as an advance. Keep the best construction, restrictions, failed cases and outstanding proof obligations separate.
- **Changed premise.** Keep the old record. Use [trace and retest](../CLI.md#trace-a-claim-and-test-a-correction) for changed evidence or [amend the objective](../CLI.md#join-work-in-progress) when the question itself changes.

## Start with a question

You can ask a host with the [Z-Factor skill](../.agents/skills/z-factor/SKILL.md) to do the work directly.

> Use Z-Factor to test whether our approximation still holds at the boundary. Reproduce a known interior case. Look for the smallest counterexample. Leave a script I can run and identify which parameter range is still unchecked.

To keep a run on disk, use `./research --native --run research-runs/boundary --goal-file question.md`. The command gives the active agent a request. It does not start a second model. Use the [model interface](connect.md#run-a-model-command) for an unattended command-line agent.

## Start with a checker

A problem folder bundles two familiar files. [The question](../examples/networks/solved/objective.txt) is plain text. [The project configuration](../examples/networks/solved/project.json) identifies a trusted checker, its working directory and its inputs. Read the commands before running them. The checker runs with your permissions.

Try this complete exchange from a checkout or kit. The Python snippet plays the role of the investigator and constructs a network. The separate checker counts paths, checks all pairs and establishes optimality. No model is needed.

```sh
work=$(mktemp -d)
./research --native --problem examples/networks/solved --run "$work/run" > "$work/request.json"
python3 - "$work/request.json" <<'PY' | ./research --submit "$work/run" -
from itertools import combinations
import json, sys

with open(sys.argv[1]) as source:
    request = json.load(source)
pairs = list(combinations("ABCDE", 2))
edges = [[i, j] for i, j in combinations(range(len(pairs)), 2)
         if set(pairs[i]).isdisjoint(pairs[j])]
print(json.dumps({
    "request_id": request["request_id"],
    "strategy": "Represent each node by two of five symbols.",
    "claim": "Joining disjoint pairs attains the counting bound.",
    "certificate": {"nodes": len(pairs), "edges": edges}
}))
PY
./research --handoff "$work/run"
```

Expect `verified` and a ten-node network. To try an existing answer instead of generating one, keep the same temporary directory and run a different problem.

```sh
./research --problem examples/thermal --record examples/thermal/answer.json --run "$work/thermal"
./research --export "$work/thermal" --attempt 1 --test-replay --out "$work/thermal.zip"
```

## Bring your own problem

Put `objective.txt`, `project.json` and your checker in one directory. For example, the configuration below uses the adjacent Python file and dataset.

```json
{
  "verifier": ["python3", "-IBS", "check.py"],
  "evidence_files": ["check.py", "objective.txt", "measurements.csv"],
  "knowledge": "isolated"
}
```

The checker reads one JSON object on standard input with `objective` and `response`. Validate that the objective matches the task your code actually tests. Read `response.certificate` and compute the conclusion from the evidence. A certificate can be an edge list, a parameter vector, a calculation or a path to a registered proof artifact. Keep the decisive inputs in `evidence_files`. Changing a registered file makes earlier evidence stale. Undeclared changes can go unnoticed.

Return one JSON object with `status` and `detail`. Use `verified` only for the complete objective, `partial` for a useful restricted result, `conditional` with explicit `assumptions` for a premise-dependent finding, or `unresolved` when the check fails. Put the exact statement in `verified_claim` where applicable. For a checker that only ever tests a subclaim set `"verifier_scope": "claim"` in the configuration. [Verifier contract and controls](../CLI.md#calibrate-a-verifier-during-research)

## Track the gap

In a maximization problem, a feasible solution can establish a lower bound and a counting argument an upper bound. For a minimization problem their roles reverse. Have the checker emit a `progress_metric` only when the certificate supports the number.

```json
{
  "status": "partial",
  "detail": "A feasible timetable uses 12 slots.",
  "progress_metric": {
    "name": "minimum slots",
    "scope": "all feasible schedules, week 4",
    "integer_bound": "upper",
    "direction": "min",
    "value": 12
  }
}
```

If a later certificate proves that at least 10 slots are needed, use `"integer_bound": "lower"` and `"direction": "max"` with the same name and scope. The endpoints are 10 and 12, a gap of 2. A 13-slot solution leaves the stronger 12-slot witness in place.

- Only explicit inclusive bounds on the same integer quantity can pair. Ordinary scores stay one-sided. Exact fractions use `{"numerator": 23, "denominator": 2}`. A lower bound of 11.5 becomes 12 and an upper bound of 11.5 becomes 11.
- The engine compares the latest eligible metric against certificates from the same verifier configuration, scope, registered inputs and dependencies. Conditional or assumption-bearing results do not form a pair. A later researcher correction can withdraw an endpoint.
- A zero gap calls for a check of the joint argument. A negative gap signals a contradiction. Inspect both certificates and the verifier before relying on either. Correctness still depends on the mathematics behind the checker.

## Pick up where another agent stopped

```sh
./research --demo networks --run "$work/network"
./research --progress "$work/network"
./research --progress "$work/network" --attempt 2
./research --handoff "$work/network"
./research --resume "$work/network"
```

Progress shows the two local bounds and the attempt number for each one. Attempt 2 contains the actual 41-node construction. The third candidate failed. The handoff gives a failing pair and links to both surviving certificates. Its upper bound of 53 is local. The [public upper bound of 47](https://leapsinbounds.org/constants/degree-diameter-4-3/) comes from a separate proof. Resume returns the outstanding request with source leads and the original question intact.

If the search stalls, look for the restriction shared by the failed attempts. [Compare different representations](discovery.md), test the smallest case where two approaches disagree or [search earlier work within the project’s permissions](../CLI.md#effort-direction-and-prior-work). Reread the original sources before treating an apparently stronger result as new.
