# Plug in a model adapter, search tool and checker

This small engineering investigation certifies the shortest route in a synthetic directed network. The configuration binds three standalone commands. It requires Python 3.10+ on a POSIX system and uses the standard library.

From the repository root, run:

```sh
run_dir=$(mktemp -d)
./research --config examples/plug-in/config.json \
  --goal-file examples/plug-in/objective.txt --run "$run_dir"
python3 zfactor.py report "$run_dir"
python3 -S examples/plug-in/test.py
```

The report certifies an exact minimum of **7** after two rounds. The first round requests a tool observation. The second submits that observation as a candidate for independent verification. The test also runs two adverse submissions through the engine.

| Command in config | Input on stdin | Output on stdout |
| --- | --- | --- |
| `model` | Request packet with `request_id`, `objective` and previous observations | Candidate or capability request with the same `request_id` |
| `capabilities.route_search.argv` | `objective` and the model's `input` object | Observation containing a proposed route, total cost and vertex labels |
| `verifier` | Original `objective` and submitted `response` | `status`, `detail` and, on acceptance, `verified_claim` |

`replay_adapter.py` is deterministic and makes no inference calls. Replace its `model` argv with your own adapter to use a standalone model. For a native host, remove the `model` entry and use the JSON request returned by `./research --native`. Return your candidate on stdin to `./research --submit RUN -` for the next request or status. The [CLI guide](../../CLI.md) describes both routes.

`search.py` proposes a route and vertex labels. `check.py` independently reads the supplied network, checks the route cost and checks that the labels satisfy `label[v] - label[u] <= weight(u, v)` on every directed edge. Summing these inequalities along any S-to-T route gives a lower bound of `label[T] - label[S]`, which the supplied route attains. The checker rejects a genuine route of cost 8 presented as optimal and rejects the original certificate under a changed objective that merely asks for a route of cost at most 8.

To adapt the example, copy the directory into your project. Replace the objective, inputs, capability and checker, then update the command argv and `evidence_files` in your copy of `config.json`. The command working directory defaults to the config's directory. Include trusted dependencies and data that the checker actually uses in `evidence_files`, and keep logs on stderr so stdout contains a single JSON object. Bind your verifier to the objective it supports. If you move only the config, copy its relative dependencies too. If the capability fails, the run records a tool failure and the replay stops at the missing observation. If the checker rejects a candidate, its detail identifies the failed obligation.

## Try another network

Each row in `network.json` has a source name, a destination name and a signed
integer cost. If two arcs share their endpoints, a route identified by vertex
names can take the cheaper one. The checker still tests every arc. For example,
the two-step route below beats the direct edge even though its first hop alone
costs more.

```sh
python3 -S - <<'PY'
from pathlib import Path
from runpy import run_path

root = Path("examples/plug-in")
edges = [["S", "T", 1], ["S", "A", 2], ["A", "T", -5], ["A", "T", 4]]
candidate = run_path(str(root / "search.py"))["search"](edges)
packet = {"objective": (root / "objective.txt").read_text(),
          "response": {"certificate": candidate}}
print(run_path(str(root / "check.py"))["verify"](packet, edges)["verified_claim"])
PY
```

The minimum is **−3**. For signed costs the solver uses
[Johnson’s reweighting](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.weighted.johnson.html).
Bellman–Ford supplies a potential `p` so each reduced cost
`w(u,v) + p(u) − p(v)` is nonnegative. Dijkstra can then stop at T. Assign
T’s reduced distance to every unsettled vertex, including isolated components.
This preserves each reduced inequality. Adding the potential back and
normalizing S to zero gives labels for the original costs.

A negative cycle **anywhere** rules out the required all-edge certificate.
A disconnected negative cycle alone says nothing about the S-to-T minimum.
The capability stops with a diagnostic in that case or if T is unreachable.
Use a fresh run after changing the graph or checker. Existing certificates
refer to the original bytes.

## Executed checks

The regression command passed in a fresh Python 3.14.7 virtual environment created with `--without-pip`, in a clean directory containing only the runtime files, integrations and this example. Elapsed wall time was 1.55 seconds, excluding setup.

A separate active Codex agent submission used the native host protocol and supplied route `S → A → B → T` with labels `S: 0, A: 2, B: 3, T: 7` directly. The report recorded one host submission and the checker certified 7.

## Check a verifier before research

From the repository root, run the accepted minimum, a translated set of potential labels that gives the same lower bound, and a feasible route incorrectly claimed to be optimal.

```sh
python3 integrations/check_controls.py --config examples/plug-in/config.json \
  --goal-file examples/plug-in/objective.txt --controls examples/plug-in/controls.json
```

An exit code of zero confirms all three expected decisions for the recorded inputs.

## Portable regression

After copying this example into your own project, run its full regression against your installed engine with `Z_FACTOR_ROOT=/path/to/Z-Factor python3 test.py`. Inside the original checkout the script finds the engine automatically.
