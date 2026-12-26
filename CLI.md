# Run an investigation

Use `./research` at the repository root or `./.z-factor/engine/research` from an [installed project](docs/connect.md#set-up-z-factor-in-a-project). Only the parts you call are required.

| Goal | Command |
|---|---|
| Save the interactive graph inspector | `./research --demo networks --html > lab.html` |
| Solve a small problem and keep an open case | `./research --demo networks --run RUN` |
| Start with a trusted [problem folder](docs/problems.md) | `./research --native --problem DIR --run RUN` |
| See real measurements revealed in four stages | `./research --demo` |
| Plan the next four of sixteen tests | `./research --suggest experiments.csv --batch 4 --remaining 16` |
| Search a cheap objective in Python | [Import explore](docs/discovery.md#keep-useful-alternatives-in-python) |
| Start a saved investigation | `./research --native --run RUN --goal-file objective.md` |
| Supply a reply | `./research --submit RUN answer.json` |
| Inspect a checkpoint | `./research --progress RUN` |
| Retrieve one certificate and check its evidence status | `./research --progress RUN --attempt 2` |
| Print a Markdown handoff | `./research --handoff RUN` |
| Continue with a new observation | `./research --resume RUN --context-file measurement.md` |
| Review a correction | `./research --trace RUN --impact` |
| Reproduce a result elsewhere | `./research --export RUN --attempt 1 --test-replay --out result.zip` |

Use a new path for RUN when starting. Reuse that path on subsequent calls. A [worked example](examples/thermal/README.md#check-the-two-new-designs) includes a real verifier and detached replay.

The core uses the Python standard library and POSIX file locking. Use Python 3.10+ for the full test and example suite. A host with model and source tools supplies research capability. The bundled smoke test works offline.

On macOS the command runner uses [`os.waitid`](https://docs.python.org/3.13/library/os.html#os.waitid)
when available and [`kqueue`](https://docs.python.org/3.12/library/select.html#kqueue-objects)
on Python 3.10–3.12. Both leave the exit status available for the owner to
collect. If an older checkout reports a missing `os.waitid` on macOS, use
this checkout or run that revision with Python 3.13+ on `PATH`. Then try
`python3 -S examples/plug-in/test.py` with the same interpreter.

The public commands are `./research` and `python3 zfactor.py`. Older integrations can continue using `xfactor.py` and their original operation IDs.

## Plan from a table

```sh
./research --demo --table 0 | ./research --suggest - --batch 4 --remaining 16
```

Use columns `id`, numeric inputs, then `score`. A blank score is eligible. Mark committed work `pending`. The default output is JSON. `--ids` prints a single-column CSV. Use `--minimize` for a cost and `--remaining` for the number of uncommitted slots including the current batch. The [experiment guide](docs/experiments.md) covers the Python API, output fields, assumptions and examples. The command fits a local predictor. It makes no language model calls and writes no checkpoint.

## Native agent

Ask your host to use the [skill](.agents/skills/z-factor/SKILL.md) on a question, URL or problem name. It can work directly, use a trusted local verifier or keep a run on disk. A UTF-8 goal file preserves the objective verbatim.

```sh
./research --native --goal-file objective.md --run research-runs/problem
./research --submit research-runs/problem answer.json
./research --progress research-runs/problem
./research --resume research-runs/problem
```

The first command returns a JSON request. Your host answers it using the exact `request_id`. Submit one JSON reply from a file or pipe it to `./research --submit RUN -`. This returns the next request or the run status. A terminal status includes the checker's finding when applicable. For a reply to the same request that has already been accepted, the identical submission does not add another attempt. A changed or stale reply may be rejected. After a lost response, inspect `--progress` and the last external effect before retrying.

Use a trusted `--config` to add a verifier. An unverified claim remains open. For an answer you already have, use [record](#record-a-result-you-already-have) without a request ID. Existing callers can use `python3 zfactor.py submit RUN -` for just the verification receipt, `next RUN` for a request or `report RUN` for a Markdown report.

### Work with evidence

`--problem DIR` reads the exact text in `DIR/objective.txt` and the commands in `DIR/project.json`. Check the configuration before using it. The flag replaces `--goal-file` and `--config`. Combining it with a catalog is an error. An explicit `--native` accepts only configurations without a model command. [Copy a working problem](docs/problems.md).

Read `--progress RUN` without waiting for the model. If compatible integer bounds are available, `best_checked.bounds` identifies both attempts, projected integer values, the gap and its state. A request carries the same information under `checked_progress.bounds`. That field is null for a one-sided unconditional integer comparison and can be absent from older requests. For `open` the gap is positive, for `meet` it is zero and for `conflict` it is null. Matching bounds alone never mark an objective verified. [Comparison rules and example](docs/problems.md#track-the-gap).

Use `--progress RUN --attempt N` to read the submitted certificate, `effective_check` and `evidence_status` without running a command from the project or spending a round. Check for later researcher context and changed inputs before reuse. For a short local summary use `--handoff RUN`. Its links point to files on this machine. For a portable replay use `--export`.

### Keep a previous request in a host

A host that already retains the last full request can use `./research --submit RUN - --changes`. Read the returned JSON object and expand it against that same request before using the result. This opt-in reduces [data transferred on continuing runs](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/update-cost/README.md). Default requests, cold starts and the on-disk research record stay self-contained.

```python
from integrations.continuation import expand

try:
    current = expand(previous, message)
except ValueError:
    current = fetch_next()  # Have the host run python3 zfactor.py next RUN
```

`expand` also accepts a full request or status. Keep `current` as the base for the next submission only when it has a request ID. For a missing base, lost response or interrupted session, use `next RUN` or `./research --resume RUN`. The digest detects reconstruction mistakes. Trust and permissions still come from the caller. A host that passes the expanded request to a new model context pays for the full input.

## Record a result you already have

Save the question as `objective.md` and the response as `answer.json`. Supply a trusted project checker if available. This example assumes a closed calculation on supplied data.

```json
{
  "strategy": "Read the supplied measurement.",
  "claim": "The value in the file is seven.",
  "certificate": 7,
  "research_check": {"local_calculation": "The question asks only about this file."}
}
```

```sh
./research --record answer.json --goal-file objective.md --config project.json --run research-runs/value
./research --trace research-runs/value
```

Use exact integers, fraction objects or strings when a decimal would change value on a JSON float round trip. The engine rejects such numeric literals. Use a configuration without a model command. A catalog card referencing a configuration uses its declared `workdir`, resolved relative to that configuration. Omit both `request_id` and `tool_call`. For stdin use `--record -`. A supplied objective must match the original byte for byte in UTF-8. Provide the usual intake for an external result and name its sources. A first submission binds one request, uses one attempt and returns status without a model call. A missing checker leaves the claim unresolved. If a checker stops after the reply is saved, inspect its effects and `--progress RUN` before using `--resume RUN`. Use the ordinary submit command for a pending request.

Use [the evidence guide](docs/evidence.md) to check assumptions, source attribution and changes in dependent results. See the [paired timing experiment](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/record-cost/README.md) for the cost of keeping a ledger.

## Retry a timed-out command

Ordinary `./research --resume RUN` uses the same deadline. If a command repeatedly runs out of time, use `./research --resume RUN --command-timeout 120` to allow 120 seconds per subsequent command in that active run. Choose a positive number up to 86400. This explicit change is saved in the run with the previous limit, current attempt count and pending request ID. It leaves the original project configuration, checker identity and number of rounds intact. Check the effective limit with `./research --progress RUN`. Use `timeout` in the config to set the initial limit.

A model timeout leaves the unanswered request pending. A checker timeout keeps the submitted reply for retry. A changed input or new context can still require a fresh request. Report any changed limits separately in fixed-budget comparisons.

## Standalone models and project tools

For a model that accepts a prompt on stdin, start with `./research "Your question" --model YOUR_COMMAND`. The driver supplies the prompt and the request ID. Add `--config project.json` **before** `--model` to use a project checker or tool. [Model connection guide](docs/connect.md)

Use `./research --config project.json --goal-file objective.md --run RUN` for a project-selected command. The core sends one JSON object on stdin and expects one on stdout. A config can register a model, source notes, checker and optional tool commands. Paths resolve from the config's working directory. A trusted config can set `evidence_root` when its registered verification inputs live in a different directory.

```json
{
  "model": ["my-research-model"],
  "verifier": ["python3", "verify.py"],
  "evidence_files": ["verify.py", "observations.csv"],
  "live_research": true,
  "timeout": 120,
  "memory": true
}
```

Replace the example command and files with your project's trusted tools. A model response echoes `request_id` and supplies `strategy`, `claim`, `certificate`, `sources` and `next_action`. For a new research brief the packet specifies required fields and types. A configured capability has a name, description and argv. The model requests it via `tool_call` with `name` and an `input` object. Its observation feeds the next round. Each model round uses one attempt. A trusted capability that exits unsuccessfully may emit a JSON object with a short `research_failure` string on stdout. The engine keeps up to 800 characters of this opt-in explanation with the unresolved exit status, so a later researcher can diagnose the failure. Other stdout fields and raw stderr are excluded from the research record.

The verifier receives the original objective and response and returns a JSON object with `status` and `detail`. Use `verified` only when the certificate establishes the required claim. Use `partial`, `conditional` or `unresolved` for the corresponding limits. Include a precise `verified_claim` when available. The report distinguishes the checker finding from model prose. Commands run with the caller's permissions. Choose side-effect-free verifiers and retry-safe capabilities.

Use `--mailbox DIR` when the host exchanges requests and replies through files. To start with an existing checker, run `./research --mailbox exchange --config checker.json --goal-file objective.txt --run research-runs/first`. Supply a checker-only config. The model transport comes from the command line, while evidence paths and the checker keep their configured working directory. The responder reads a pending request, echoes its request ID and posts the reply using `python3 integrations/mailbox.py answer exchange` on standard input. The built-in transport reads ordinary files directly. A timeout preserves the pending ID. Cancelling a running mailbox wait keeps the original request file, marks it cancelled and rejects late replies. Resume with `./research --resume research-runs/first` after the responder is available. [Mailbox adapter](integrations/mailbox.py) · [Recovery measurements](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/mailbox/README.md)

A primary verifier can score feasible candidates with an optional `progress_metric` in its verdict. This example uses an integer residual.

```json
{"name":"absolute residual","scope":"registered calibration on integer settings","direction":"min","value":5}
```

For an **inclusive bound on an integer quantity**, the verifier may also put `"integer_bound":"upper"` with `"direction":"min"` or `"integer_bound":"lower"` with `"direction":"max"` in its metric. The checked target must take integer values. This permission comes only from the registered verifier. Source assessments quote the original bound without the flag. The comparison retains the exact fractions and also records their implied integer bounds. For example, an upper bound of 401/2 already implies at most 200 classes. Keep continuous measurements and strict inequalities outside this option. [Replay that inference](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/prior-credit/README.md#when-a-fraction-already-implies-the-integer-result)

A command-only host can compare several proposed witnesses in one tool round by registering the optional [candidate probe](docs/probe.md) with a side-effect-free checker. Submit the selected witness for the run’s official check.

Register the checker and its inputs in `evidence_files`. Use `min` or `max` and specify the feasible set and assumptions in `scope`. The next packet and `status RUN` expose `checked_progress`, which locates the best comparable primary certificate and compares it with the latest attempt. A terminal submission or resume still reports the best attempt after the budget runs out. Retrieve its original witness with `status RUN --attempt N`. A changed checker, changed inputs, or different assumptions can invalidate the comparison. Supplementary claims remain available separately. For a fraction use a value such as `{"numerator":7,"denominator":11}` with integer fields and a positive denominator. Comparisons use exact arithmetic even when two values round to the same floating-point number.

If a different checker can establish a narrower result, attach that result to the saved attempt. A trusted config supplies `verifier` and its relative `evidence_files`, including the checker and the data it uses. The proof JSON contains the attempt's `request_id` and the checker's `certificate` payload.

```sh
python3 zfactor.py check-claim RUN --attempt N \
  --config checker.json --certificate proof.json
```

The checker receives the exact original objective. Status, report and the next research packet show recent supplementary checks and their source records. A changed input withdraws the finding pending recheck. Repeating the command with unchanged inputs reuses the record. The primary verdict keeps its original scope.

## Trace a claim and test a correction

```sh
./research --trace RUN
./research --trace RUN --against review.json
./research --retest RUN
./research --retest RUN --all
```

Use `./research --trace RUN --claims` for the current statements, assumptions, source references and prerequisite attempt numbers. Use `./research --retest RUN --claims` for the same view after checking. Both report the count in each state, including findings left out of the list. A current partial or conditional result still has that status. Open the full trace for receipt hashes or a post-run comparison. [Output costs and checked answers](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/repair/README.md#reading-the-current-claims)

To check a single conclusion, use `./research --trace RUN --attempt N` to inspect the certificate and its prerequisites. `./research --retest RUN --attempt N --claims` checks affected items in that set. Add `--all` to include unchanged certificates in the same set. Counts cover only the requested proof. Other results can still be stale. Use `./research --trace RUN --impact` to see the remaining work and the ordinary `--retest RUN` to finish it. A focused trace still includes later source assessments from the rest of the investigation. [Costs and limits of focused checks](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/on-demand/README.md)

For a long run, use `./research --trace RUN --impact` to list just the noncurrent findings and count every state. Use `./research --retest RUN --impact` to get the same summary after checking. The summary includes earlier unresolved attempts. It keeps direct input changes visible even on a blocked claim. `unavailable_inputs` identifies the subset of `changed_inputs` that could not be read. `invalidated_by` lists the immediate premises that lost support or changed since that conclusion was checked. Follow the attempt numbers to inspect earlier links. The full trace remains the record of statements, sources and hashes. Use it for `--against` comparisons.

The trace reads the existing ledger and hashes the registered inputs. Each row names the attempt, checker statement, assumptions, sources and prerequisite attempts. If a recheck supplied the verdict, the trace and `status RUN --attempt N` include `recheck`, a one-based index into `state.json`’s `rechecks` list. The index spans all attempts in that run. Only a current finding has its recorded support. The `source_assessments` list identifies the exact research attempts that recorded literature or novelty evidence. A trace runs no commands. Retest runs **the trusted verifier from that run**. Inspect its configuration before using it on a copied run. Retest saves each new verdict before moving on. The default follows changed evidence through its dependents. `--all` also checks unchanged certificates and reruns the current checker when it had no registered inputs. A result without registered inputs describes a past invocation. Its current validity cannot be inferred even if the checker reported success. Neither spends a model round. For a withdrawal or question about interpretation, add a [researcher note](#join-work-in-progress) to the relevant attempt. A new submission must address that concern.

To check a new publication against a finished run, use `--trace RUN --against review.json`. Supply a [source assessment](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/prior-credit/review.json) with `prior_bounds` or an exact-candidate `comparison`. Match the checker’s conditions in `comparison.assumptions`. When a comparison cites the same URL, version and locator as numeric bounds, their metric name, direction, scope and assumptions must agree across readings of that passage. If one table covers several experiments, cite individual rows. Ambiguous interpretations stay in the source history. Each numeric bound is still evaluated on its own.

The original trace stays intact. The output adds the assessment, its input digest and a separate `post_run` field on each applicable current finding. A weaker reference cannot award improvement credit. The command reads local data only. Open the cited passage and verify the inference independently. [Replay all six historical examples](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/prior-credit/README.md)

For several papers, repeat `--against FILE` in one command. The reader checks all files before emitting a result. Identical parsed inputs count once. With multiple distinct readings, `post_run_assessments` lists them by input digest. The strongest applicable numeric bound carries a one-based `assessment` index into that list and a `source` number local to that assessment. Exact-statement matches appear in `comparisons`. A matching implication takes precedence over a weaker reading. This comparison is read-only. A later `--progress RUN` uses only the run’s own recorded sources.

The strongest comparable result in `--progress RUN` shows its own source comparison when available. Its `prior_work.baseline` uses the attempt number and the one-based source within that assessment. The Markdown handoff links to those entries in the saved run. A later review can outweigh the original comparison. Check the dated citations before making any priority claim.

If a registered file is missing or unreadable before a check, retest lists the affected attempts in `unavailable` and continues with independent branches. Read each finding’s `state` and `reason` before using it. A successful command can still report stale evidence and blocked conclusions. Restore the missing inputs and rerun `--retest`. If a checker fails after it starts, the command stops and keeps completed verdicts. After an interruption, retest recognizes a response already committed to the ledger. A pending or different response still requires attention before retesting.

For separate inputs, keep the checker and every shared file in `evidence_files`. The trusted configuration can add `"evidence_groups":{"north":["north.csv"],"south":["south.csv"]}`. Each checked certificate then selects one group with `"evidence_group":"north"`. A registered control suite can use other groups, so a calibrated verdict conservatively binds all groups. For small shared inputs, use one flat manifest.

When several results rely on exactly the same inputs and can be withdrawn together, the verifier can check them in one certificate. Include the inputs inherited through earlier results when comparing their support. A single wrong value then holds back the entire group. For individually useful subclaims, keep separate certificates and name their prerequisites. [Example and tradeoffs across 54 corrections](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/granularity/README.md)

When an argument uses checked statements from attempts 1 and 3, include `"depends_on":[1,3]` alongside its certificate. The verifier receives their statements and assumptions under `premises`, keyed by attempt number. Conditional premises also include the checker’s full `detail`. Read it for limits such as a calibration range. Check the implication and carry every applicable condition into the conditional verdict. Put material hypotheses in `assumptions` so the engine can check their presence.

Each earlier attempt needs current registered evidence under the selected checker. A change or dispute blocks dependent conclusions. Restoring the exact evidence and premise can restore an unchanged downstream verdict. An interrupted submission with changed support remains unresolved until explicitly rechecked. Z-Factor can only track declared relationships.

Use [the calibrated panels replay](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/retest/README.md) for a worked example and [detached replay](docs/passes.md) to export the ancestor requests and evidence.

## Live sources and research pathways

For a bound, record a prior implication in the applicable intake or exact-claim review. In this example the cited table and the arithmetic would need independent inspection.

```json
{"prior_bounds":[{"source":1,"locator":"Appendix D, table of seven-dimensional forests","derivation":"Sum the 7-face caps and apply the layer degree identity.","metric":{"name":"edge upper bound","scope":"unrestricted induced paths in the binary 9-cube","direction":"min","value":247},"assumptions":[]}]}
```

`source` selects the 1-based entry in that assessment's dated sources. Match the verifier’s metric name, scope, direction and assumptions exactly. Assumptions can be a list or an object of named settings. Object order is immaterial. Types and list order matter. Use an empty list for no assumptions. Status and trace report the strongest matching undisputed reference across the run. When a later report changes the comparison, `earlier_numeric_comparison` also shows the best then-available reference still in good standing, provided the original result and evidence are unchanged. Positive signed gain measures numerical improvement against those reported references only. A later comparison cannot establish earlier priority. A reported implication holds back improvement credit, and a disputed or stale finding is unchecked. [Nine-cube regression](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/discovery-and-transfer/discovery/credit.py)

New standard research runs request a live intake before candidate verification. A supplied trusted config opts in with `live_research: true`. The established cube witness retains its offline exact-check path. Repeated bounded three-cube searches can use the [optional Rust search tool](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/performance/native/README.md#bounded-three-cube-search). Old pending packets retain their original contract.

Use the host to open authoritative sources. Record a `research_check` with phase `intake`, bounded scope, and coverage of `literature`, `status`, and `overlap`. For each area report `status` and `detail`. The choices are `checked`, `limited`, `unavailable`, and `not_applicable`. Sources include `url`, `title`, publication date or `version`, `accessed_on` and the relevant `observation`. Distinguish an open entry from a new preprint, an accepted resolution, and an unverified claim. If the network or a registry is unavailable, record the attempted route and uncertainty. A search record is the model's dated observation. Its structure alone cannot establish scientific truth or priority. A construction novelty review can record an explicit map to a prior witness, an invariant distinguishing the two, or the remaining uncertainty.

When the objective is an HTTP(S) link, new live packets include `research_check.objective_url`. Include `objective_source` in the intake assessment and copy that locator to `requested_url`, keeping its query and fragment. For an opened document, set `status` to `opened` and give the `url` of its dated intake source record. State the result the document reports and its limits in the source's `observation`. If the requested URL redirects to the assigned document, preserve both addresses and use `detail` to describe the observed redirect and any effect on version or scope. If the assigned document is inaccessible, set `status` to `unavailable` and record the attempted route and uncertainty in `detail`. You can still report other dated evidence in `sources`.

Before describing a contribution as novel, set `novelty_review` to the **exact proposed claim**, repeat the targeted source checks, and record a phase `novelty` assessment for that candidate. The engine binds a structured review to its candidate. Free-form model prose still requires review. A negative search supports a scoped account of what was found.

If a prior result bears on the claim, record an optional `comparison` in that assessment. Give the one-based `source` position, a theorem, table or page in `locator`, the `published_result`, its `relation` to the candidate (`implies_candidate`, `weaker`, `incomparable`, or `uncertain`), and your `reasoning` about direction and assumptions. For example, a published upper bound of 247 implies a proposed upper bound of 250 on the same quantity and feasible set. Manuscript export binds this interpretation to the selected source version. A reviewer can open the locator and check the implication independently. An exact novelty assessment submitted without a certificate records only the review. It spends one research round and leaves the last scientific submission in place. Include a certificate to submit new scientific work in the same round.

Live investigations normally start focused. For an explicit high-risk attempt, use `./research --moonshot "QUESTION"` or `./research --resume RUN --hail-mary`. Both spellings request the same mode. The objective, permissions, checked results and round limit carry over. The next available research request asks for a materially different explanation or representation and a small experiment that could distinguish it. An answer already saved for checking finishes first. A closed run stays closed.

The model can also change course on its own. A `pathway_change` names the destination, trigger, evidence, rationale and next test. A structural bottleneck or frontier-scale problem can justify a moonshot. Return to focused work when there is a falsifiable subclaim or a recorded probe has been refuted. A genuinely different next test can revise the current approach in place using a subsequent observation or freshly assessed source. A pathway is a research decision. Its certificate still goes to the checker. [Worked transition](examples/live-review/README.md) · [Conditional reframing trial](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/reframing/ring-trial/README.md)

Run `./research --progress` from your project to find its ten most recently updated checkpoints under `research-runs/`. Use `--progress --limit 25` for a longer list. In a terminal the list shows recorded status and a command to inspect each run. Redirecting output or adding `--json` gives machine-readable results. `--progress RUN` checks the current evidence and shows the next action, including a proposed test or a correction that needs attention. Pass the explicit path for runs saved elsewhere. To authorize extra rounds, use `python3 zfactor.py extend RUN N`.

A focused response can finish in one round when it includes the live intake and a certificate accepted by an already configured verifier. A change of approach can accompany a checked certificate. A pending novelty review still requires a separate assessment. An old intake is refreshed on resume when its recording date precedes the previous UTC day. Repeating a novelty request reopens that specific claim for a fresh check.

A matching project problem card supplies the investigation’s statement and assumptions. A model may propose an interpretation. The configured brief governs subsequent research packets and manuscript exports. Equipping another verifier keeps that brief unless the new configuration explicitly supplies a replacement. A signed-integer identity inherited by older card-based runs is shown as a subclaim when the engine reopens them.

## Join work in progress

Pass the question in its original wording and add the work so far with `research --context TEXT` or `--context-file FILE`. The same options on `research --resume RUN` add the note and continue. To leave a measurement while an external model is working, use `python3 zfactor.py context RUN --file FILE` (or `context RUN "TEXT"`). The receipt identifies the saved snapshot; repeating it is idempotent.

Unanswered native requests refresh when a new note arrives. A completed external model call that missed the note consumes a round, and its proposed actions are discarded. A response already checkpointed for checking or reconciliation retains its original identity. New context on an exhausted run needs an explicit extension; completed investigations remain available for recheck or a follow-up. Notes are researcher input, separate from verification evidence.

Each run accepts up to 16 UTF-8 notes, 256 KiB each and 1 MiB in total. Short notes appear inline within a shared 16 KiB allowance. Other entries have a preview, digest and page count. Use the packet's listed read capability with `{"context_note": 1, "page": 1}` to read the saved text, 4,096 characters per page. Numbers start at one.

If new information makes a pending question obsolete, use `./research --resume RUN --reconsider --context "Neither rig is available; use the installed sensor."` This keeps consultations enabled, gives the model the withdrawn options, and spends no round to withdraw the question. Scripts can pin the old decision ID using `reconsider_argv`. The terminal also offers a reconsider action. A harmless note alone preserves a pending choice. A name-matched checker sees new work as a potential change of scope; its result can establish its own statement until a verifier is deliberately selected for the full revised case.

## Effort, direction and prior work

Use `research --setup --customize` to save optional defaults. A first-time host can collect them in ordinary conversation. Each new run can override them; resuming uses the run’s own settings.

| Choice | Effect |
| --- | --- |
| `--effort efficient\|balanced\|maximum` | Allow up to 2, 4 or 12 research rounds. `--steps N` or `--max-rounds N` takes precedence. Custom effort takes an explicit or saved positive limit. The host controls its own inference settings. The existing trusted config's `timeout` limits individual external commands. |
| `--follow-up focused\|related\|dynamic` | When progress stalls, stay on the original question, test a promising related claim within the remaining rounds, or let the researcher choose. A related finding has its own claim and evidence. Only the original objective can close the run as verified. |
| `--knowledge isolated\|project\|authorized` | Isolate the run, consult its project's research records, or include explicitly named source projects. Repeat `--knowledge-project DIR` for each authorized project or run store. A project profile's directory is the base for relative selections. |

Project is the ordinary knowledge scope. New launches under an existing project use its `research-runs` store, including launches from a subdirectory. A reader can import an authorized source's historical primary findings, or eligible legacy findings, as leads to recheck locally. Source runs explicitly marked project-only or isolated stay private outside their project. A trusted configuration can narrow access. Changing setup affects future runs. To narrow a saved run’s grant now, use `equip RUN --config FILE` with its trusted configuration and the reduced knowledge scope or source list. A historical `memory: false` setting prevents sharing. External lookup is shallow and bounded; it does not search an entire vault, run peer checkers or import raw researcher notes.

To refine a search without starting a run or changing a note, use `./research --recall RUN "Compare both detector thresholds under load"`. This searches other runs permitted by the saved settings. It uses the explicit query alone, even when the current run has a pending request. Try the equipment name, condition or registered evidence group. To inspect this run's own findings use `--trace RUN`. Historical search returns up to three leads. Repeated labels and units can distinguish similar measurements. A request for an unseen combination may return nothing even when each label occurs somewhere. For a comparison, name the cases together. If you want to test a guess, search by the experimental settings first. Including a guessed value can hide a contrary observation. Always inspect the source and recheck its assumptions. [Examples, mistakes and recovery tests](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/recall/README.md)

If the automatic matches mix up experimental settings, inspect the registered local findings. Use the tokens printed as `ref` in the listing.

```sh
./research --recall RUN --browse "green light, comb mask, noon"
./research --recall RUN --find "green comb noon"
./research --recall RUN --browse --page 2
./research --recall RUN --pick REF1 REF2
```

Use `--find` for a known label, measured value or combination of settings. It requires all words, in any order, within one finding and its subject, status and recorded qualifications. Case is ignored. Punctuation and underscores separate words, so check signs, units and decimal points yourself. A negative search can miss material beyond a shortened preview.

Use `--browse` with a question to rank alternatives. Overlap with the finding and its conditions counts more than a word found only in a project title. Check each setting explicitly. Both searches show up to eight matches per page. Repeat the query with `--page 2` to continue. Omitting the query with `--browse` lists up to 24 records per page in project order.

Select one to three different references. The command rebuilds the list and fails if a selection has changed or become unavailable. Selections open as historical leads with the source path and attempt number. A withdrawal is a warning. Reading a listing or selecting records spends no research rounds, writes no index and runs no verifier. Both operations cover other shared runs in the same project with current registered evidence. They exclude disputed attempts, unchecked proposals and external projects. An empty page leaves the research question open.

The three automatic findings can include results under different assumptions from the same investigation. A return note can help distinguish local conditions or recover a checker diagnostic. The question itself must identify the subject. The reader uses the latest note to rank matches. It never accepts the note as evidence. After a registered withdrawal the reader returns the current diagnostic, attempt, request ID when available and recheck number. A finding restored by a later check cites its later recheck number and original request ID. A warning can also point to directly affected attempts. No withdrawn answer or raw certificate is required for lookup. Inspect the original certificate with `python3 zfactor.py status SOURCE_RUN --attempt N` and test whether it applies under the current assumptions. [Correction and negative-result replay](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/research-followup/README.md)

Use `research --setup --vault DIR` to connect an existing Obsidian vault, `--create-vault DIR` to create one, or `--no-vault` to skip or disconnect. Save a checked snapshot with `research --save-note RUN`. [Notebook setup](docs/connect.md#save-research-to-obsidian)

For a local Markdown checkpoint elsewhere, run `python3 zfactor.py report RUN --handoff` and save the output in a **new** note. The note links to the source record and describes its assessment at export time. Import a selected note via `--context-file` and verify its applicability. In a Stack+ workspace the existing private knowledge writer can maintain the owning project note through `stack+ knowledge guide`. The core workflow also works with ordinary Markdown files.

## Research involvement

Research involvement controls how the investigator communicates with the operator. Choose `autonomous` for ordinary unattended research, `updates` for brief progress on stderr, or `consult` for those updates and a pause when a consequential choice needs the operator. A saved run keeps its mode.

```sh
python3 zfactor.py start --run RUN --involvement consult --goal-file objective.md
python3 zfactor.py drive RUN
python3 zfactor.py drive RUN --decide DECISION_ID CHOICE_ID
```

The engine returns `status: "awaiting_decision"` and a `decision` object. Show its `question` and each `choices[].label`. Keep the run path, `decision.id` and the corresponding `choices[].id` together so the host can send the user's selection with `drive --decide`. In chat, ask the question and wait for the person's reply. An interactive `./research` session with a connected model shows the question and choices. Scripts can read the same packet from `zfactor.py` or a noninteractive launcher. Append the selected choice ID to `resume_argv` and execute that argument list on the originating host.

A model request in `consult` mode includes a `consultation` example. Return an optional `decision` when a preference only the user can supply would change the next step. Choose routine methods independently and follow priorities the user already gave. For example, if there is time for one more measurement, the user might prefer to repeat a promising result or find out whether it holds in another case. Ask one question of up to 320 printable characters. Give two to four choices with distinct labels of up to 160 printable characters. Use distinct IDs matching `[A-Za-z][A-Za-z0-9_-]{0,31}`. Write each label in terms of the outcome the user cares about.

Reopening a pending question uses no model rounds. The engine saves the selection before requesting more research and passes it to the model as `operator_decision`. Later requests in the same consulted run may include the most recent choice as `previous_operator_decision`, after checking its original evidence and configuration. This helps a fresh host remember the user's preference across intervening work. The separate field records historical context. After an interrupted answer, retry the same decision ID and choice ID. If the engine rejects a stale ID, read the current packet and show any new question before asking for a selection. Changed findings, assumptions, registered inputs or configuration can expire a choice. A completed investigation or exhausted attempt budget takes priority. To release a pending question, run `python3 zfactor.py drive RUN --involvement autonomous` or select `updates`. A choice directs work within the existing objective and permissions. All scientific conclusions still require independent evidence.

## Notebook and proof simplification

For a readable offline snapshot, run `python3 integrations/notebook.py RUN --output notebook.html` and open the file in a browser. The notebook separates current evidence from historical assessments and connects pathway decisions to the corresponding attempts. Use the per-attempt retrieval command to inspect a witness locally. Add `--include-certificate N` to embed a reviewed certificate of up to 2 KiB in the exported notebook. Choose a new output path. Review the contents before sharing a private investigation.

Ask for a simpler proof after verification. The host runs `python3 integrations/passes.py simplify RUN`, obtains the basis, and submits an alternative certificate to `python3 integrations/passes.py check-simplification RUN -`. The trusted verifier must check both certificates for the same stated claim and evidence, and measure a strict reduction in the same named unit. The accepted alternative is a companion. The original stays in the run. If the checker cannot establish the comparison, retain the original. [Checker contract and limitations](docs/passes.md) · [Worked example](examples/passes/README.md)

Live follow-ups may retrieve a recent supplementary check whose claim matches the new objective. Each lead links back to the original attempt and receipt. Its original evidence is checked for drift before delivery; the new objective still needs its own verification.

## Recovery, evidence and isolation

Use `./research --progress RUN` to inspect the latest committed checkpoint while a model, tool or verifier is running. It reports completed rounds, the round limit, the configured per-command timeout, the latest assessment and the next action. This read-only command leaves a pending request intact. Provider token counts and billing come from the host's own usage records.

When comparable certificates exist, progress and the portable handoff also identify the best current value, comparison scope, assumptions and exact certificate location. A later, weaker submission stays in the history. Changed registered data and operator-disputed submissions lose their current ranking.

A researcher can add a concern after a run closes with `zfactor.py context RUN --attempt N -- TEXT`. A note on the completed finding reopens its interpretation within the existing round limit. The previous checker continues to supply scoped findings. To establish full resolution again, review the new premise and equip a trusted configuration with an explicit `"verifier_scope": "objective"` covering it. An exhausted or cancelled run can retain a correction without spending a round. Working notes guide investigation; material changes to the question belong in a separately authorized scope amendment.

To end scheduling for a run, use `./research --cancel RUN`. An active driver stops waiting for a model reply and closes the local model process group. This does not recall work already sent to an external service. Late replies are discarded. A verifier or tool already processing a submission can finish and commit its receipt. A busy writer can return `cancellation_requested` before that checkpoint. The stop request survives an interrupted driver and prevents another round on ordinary resume. Use `python3 zfactor.py report RUN --handoff` to carry checked work into a new investigation. For a temporary terminal interruption, Ctrl-C and `./research --resume RUN` retain the normal recovery behavior.

Each configured model, verifier or capability runs in its own POSIX process group. Each command has a separate guardian tied to its caller by a pipe. A hard kill of the top-level driver closes the pipe and stops its active local worker group. The inner timeout stops its workers even when the outer caller continues. An outer timeout closes that pipe and stops the nested command. Manuscript compiler and optional setup Git commands use the same supervision. When the command exits, times out, or is interrupted by Ctrl-C, the driver stops workers that still belong to that group. Commands should wait for workers whose output they need. A worker that creates a new process group or session must manage its own lifetime. An external service manages cancellation of its own submitted jobs. Killing the guardian itself can prevent local cleanup.

Source documents, handoff notes and certificates may contain untrusted text. Read them as evidence. The active host controls filesystem and network access for native work. Standalone adapters and verifiers run trusted configured commands with the local account’s permissions. For source-supplied code, use an authorized isolated runtime with disposable writes, read-only inputs, resource limits and no credentials. When that runtime is unavailable, inspect the material as data and use an independently written checker. Wall time, tool grants and model-provider billing limits belong to the corresponding host or service.

A project can opt into the restricted numeric SQL evaluator for finite integer calculations supplied in a source. It enforces a query capability allowlist, work, heap and wall-time ceilings. The scale example independently recomputes each returned value before accepting the scientific result. [Evaluator contract, containment boundaries and replay](docs/isolation.md)

The driver commits a pending response before it invokes the checker. After an interruption, `drive` recovers the committed answer. The 1 MiB limit applies when a reply arrives. A saved response can be larger because an earlier release indented the JSON or the engine added the request ID. Resume accepts those saved responses and retries the independent check with the original certificate. If the model was interrupted before returning it, another call may be necessary; adapters can use the stable request ID for idempotency. An ordinary nonzero model exit or malformed answer consumes an attempt and leaves a bounded copy of adapter stdout. A temporary exit of 75 or timeout keeps the request pending.

A retry of a committed scientific reply retrieves its effective assessment by request ID without appending another attempt or invoking the verifier. Changing a scientific field under that ID is a conflict, including changing an integer to a Boolean. Rechecks and new research requests can deliberately repeat a measurement. If further search leaves the strongest witness unchanged, use `python3 zfactor.py status RUN --attempt N` to retrieve its exact certificate and current assessment without spending a round or invoking the verifier. The receipt labels current, stale, superseded, or unregistered evidence. Record new search limits or verify a new exclusion separately.

For a configured tool that makes a deposit, creates a job, or otherwise changes an external system, set `"delivery": "at_most_once"` in that capability. Put the destination and immutable artifact identity in the tool input. Z-Factor records its intent before invoking the command. Repeating the same tool and input within that run reuses a returned observation. An interruption with no saved return produces `needs_reconciliation` and an `operation_id`. Use an authorized read-only lookup at the destination to learn what actually happened. Every configured capability receives `X_FACTOR_OPERATION_ID` in its environment so a cooperating receiver can record the same identifier. Separate runs and calls made outside the framework have their own delivery semantics. Verification commands should be safe to repeat.

Use `python3 zfactor.py equip RUN --config FILE` to attach a reviewed verifier or replace a trusted configuration. Retain settings such as the live-research policy and selected tools. Use `equip RUN --config FILE --next` to receive the refreshed packet or terminal status in the same call. Submit the candidate with the request ID from that packet. Repeating this command with an unchanged configuration reuses the pending request. A response already checkpointed for checking retains its request ID. Resume it to check that saved candidate under the selected configuration. Use `recheck RUN` to verify the latest saved certificate without another model call. Declared evidence files are hashed before and after verification. A changed or missing tracked input withdraws current verification credit until recheck. When files remain readable, the stale verdict names up to eight changed inputs and reports the total. After a recheck changes a recent candidate’s verdict, statement, scope or registered inputs, the next model packet links its current and historical assessments under `previous[].revised_from`.

If changed registered inputs withdraw all comparable measurements, `research --resume RUN` and `status RUN` return a `recheck_candidate` with the strongest historical value from the most recent comparable input snapshot. Inspect the changed inputs, then run the returned `recheck_command` to recheck that original witness in place. From the engine directory the same operation takes this form.

```bash
python3 zfactor.py recheck RUN --attempt 2
```

Use the indicated attempt number. The verifier receives the original response and request ID. After you replace a verifier, its predecessor’s findings can appear as `unregistered`. Review the new checker and explicitly `recheck` each affected certificate in dependency order. Use `./research --trace RUN --claims` afterward to see what is current. A successful recheck records its verdict without spending a model round. On an earlier attempt it updates that certificate’s receipt and current ranking. The latest submission still determines the run’s status. You can recheck a stored attempt while a native request is unanswered. Fetch the current packet afterwards. Recover a response already saved for checking before rechecking another attempt.

Use this command to attach a reviewed configuration and recheck the latest saved certificate in one call.

```sh
python3 zfactor.py recheck RUN --config FILE
```

A changed configuration invalidates an unsubmitted request. An ordinary retry of the same configuration keeps its revision and pending request. After an explicit concern reopens completion, re-equipping an objective-scoped checker records the renewed decision about scope. To recheck with an unanswered request, specify the committed attempt or pass the reviewed configuration. Changed evidence refreshes the next request. Recover a response already saved for checking before using this option. The configuration is saved before the verifier runs. If the verifier fails, fix the cause and retry `recheck RUN` or repeat the same command. With no outstanding request, reusing the same configuration and working directory keeps the existing revision.

When a verifier is attached during live research, it defaults to `"verifier_scope": "claim"`. Its accepted statement remains verified while the investigation continues within its remaining budget. A trusted configuration can specify `"verifier_scope": "objective"` when the checker covers the original question in full. A preconfigured verifier supplied at the start keeps its existing completion behavior unless the configuration selects claim scope. A model response cannot change the verifier’s scope.

To calibrate a new checker, run `python3 integrations/check_controls.py --config CONFIG --goal-file OBJECTIVE --controls CASES.json`. Each named case supplies a certificate and the expected checker status. Add `expected_claim` to test the exact proposition. Include a valid witness, a valid alternative representation, and a plausible violation of an original assumption. The command tests all declared expectations against the registered inputs and exits unsuccessfully on a mismatch. [Working control cases](examples/plug-in/controls.json)

A resumed packet can also expose `recorded_attempts` for this run. Search the catalog by method or finding, read the effective check for an attempt, or reconstruct its previously submitted certificate. [Packet examples and paging](docs/connect.md#resume-a-run)

A saved configuration records its working directory. After moving or copying a run, equip a configuration pointing to the intended destination before rechecking. Keep blind trials in separate collections and turn off sibling memory via `memory: false`. A live run can surface a scoped finding from a matching earlier attempt even if that investigation ended on a failed approach. Its record path and attempt number let the model inspect the original certificate. A spare result slot can carry both a primary construction and a supplementary claim about the same attempt. A matching failed certificate may appear as `candidate_diagnostic` with the registered checker’s observation and request ID. Recheck the original inputs and assumptions before applying either finding to a new problem.

### Calibrate a verifier during research

Set `verifier_controls` to the name of a JSON controls file in the trusted configuration’s `evidence_files`. Register the checker and the scientific inputs it uses, too. The [route controls](examples/plug-in/controls.json) show the format. Supply a known acceptable certificate and a plausible wrong certificate. Up to 16 cases can declare their expected status and, optionally, an exact checked statement.

For each verifier verdict, including a rejection, the engine runs the registered cases against the same objective and verifier under the original invocation’s remaining timeout. A checker wired to the wrong input format can reject a known valid case. The run then identifies the failed calibration for investigation. A disagreement keeps the candidate unresolved, identifies the failed control, and withholds its purported result. A successful receipt records the suite and case count. Changing the suite invalidates the saved evidence. The extra verifier calls use compute. For an expensive checker, the existing standalone control command supports a separately scheduled calibration. Passing known controls provides evidence about those cases. Independent validation of the scientific result still matters.

On the first request for an explicitly amended question, a bounded historical predecessor finding can appear in the native packet. It names the original objective, checked statement, assumptions, and attempt. The app rereads the linked source and suppresses it when its registered inputs, evidence or operator context no longer support it. The successor still needs its own check.
