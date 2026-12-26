# Project setup and model connections

## Set up Z-Factor in a project

**Want to try it first?** From a checkout or the extracted [release kit](https://github.com/nazeeh111/Z-Factor/releases/latest), run `./research --demo networks` for a solved problem and an open one, or `./research --demo` to choose experiments. Both work offline without setup. For just the [experiment planner](experiments.md) or [design search](discovery.md), copy `zfactor.py` into your Python project.

Give the repository URL to your coding host and ask it to install Z-Factor in the current project. For a new project, place the checkout at `.z-factor/engine`. [Z-Factor repository](https://github.com/nazeeh111/Z-Factor)

For a new installation, run these commands from your project root. They download the engine, integrations, documentation and examples. The evaluation archive and test suite stay on GitHub. If you already have a checkout, [upgrade it in place](#saved-preferences).

```sh
git clone --depth=1 --single-branch --filter=blob:none --sparse \
  https://github.com/nazeeh111/Z-Factor .z-factor/engine
git -C .z-factor/engine sparse-checkout set .agents catalog integrations docs examples
./.z-factor/engine/research --setup --project . --defaults
```

For the entire repository or a Git client without sparse checkout, use `git clone https://github.com/nazeeh111/Z-Factor .z-factor/engine` in place of the two Git commands. To restore the test suite and research history in a sparse installation later, run `git -C .z-factor/engine sparse-checkout disable` and `git -C .z-factor/engine fetch --unshallow`. The project and saved runs stay in place. [Git clone options](https://git-scm.com/docs/git-clone) · [Measured installation sizes and replay](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/installation/README.md)

Choose the registration your host reads. From the same project, pass `--host codex` or `--host opencode` for `.agents/skills/z-factor` (the default), or `--host claude-code` for `.claude/skills/z-factor`. For another skill directory, use `--skills-dir DIR` with a project-relative path. Multiple hosts can register the same checkout and share the project’s choices. [OpenCode skill discovery](https://opencode.ai/docs/skills/#discovery) · [Claude Code skill locations](https://code.claude.com/docs/en/skills)

A model command can connect over standard input and output. A host that exchanges files can use `--mailbox DIR` with a checker-only `--config FILE`. Both use the same investigation and checker format. [Model command](#run-a-model-command) · [File-based handoff](../CLI.md)

For an offline setup with a trusted checkout already available, run its local setup script. This also works with a standalone Z-Factor checkout or a checkout staged by Stack+.

```sh
python3 /path/to/Z-Factor/integrations/setup.py --project /path/to/project
```

Omit `--defaults` to choose how to participate during the first terminal setup. You can enter a number, the displayed choice, or its mode name.

- **How involved would you like to be?** Let Z-Factor work independently (`autonomous`), send you progress updates (`updates`), or send updates and ask when it needs you to choose (`consult`).

With “Ask me when you need me to choose,” Z-Factor handles routine work and pauses when your preference would change what it tries next. For example, “Both designs fit. Which matters more to you, a faster response or using less memory?”

Unattended setup defaults to `autonomous`. A host that has already collected your choices can pass the answers in one call.

```sh
python3 .z-factor/engine/integrations/setup.py --project . --involvement updates
```

**Installing through an agent.** For an ordinary installation, run setup with `--defaults` and the requested host. Unattended setup skips the optional tools and notebook. Apply an involvement preference when the researcher gives one. On upgrade, preserve the existing profile and runs. Run `--progress` to find checkpoints before starting a new investigation. [Upgrade procedure](#saved-preferences)

### Optional Stack+ skills

Choose any of the following skills during installation, or press Enter to skip.

| Choose this if you want to… | Skill |
| --- | --- |
| Find a fresh approach when an idea stalls | `creative-reframing` |
| Look up documentation for an unfamiliar public repository | `repository-docs` |
| Make a GitHub repository easier for others to use | `repo-presentation` |

An accepted selection downloads the complete skill from a pinned Stack+ revision into this project's skill directory. It includes its license and supporting files. Git and access to the source are required for the initial download. You can add skills later by repeating the flag, including when you skipped the original offer.

```sh
./.z-factor/engine/research --setup --stack-tool creative-reframing --stack-tool repository-docs
```

Open the returned skill paths to inspect what was installed. Select a skill by name in a host that reads that directory. For the rest of the library, browse the [Stack+ catalog](https://github.com/nazeeh111/Stack-Plus/blob/main/docs/stackplus-selections.md#choose-and-stage-one-method).

### Save research to Obsidian

A vault is a folder of Markdown notes. Pick an existing one or choose a location for a new one. You can make that choice during setup or later. From the project root:

```sh
./.z-factor/engine/research --setup --vault "$HOME/Research Notebook"
# To create a new folder instead:
./.z-factor/engine/research --setup --create-vault "$HOME/New Research Notebook"
```

After an investigation, ask your agent to **save the checked result to my notebook**, or run:

```sh
./.z-factor/engine/research --save-note research-runs/my-investigation
```

The returned path identifies the Markdown snapshot. In Obsidian, choose **Open folder as vault**, select the configured folder, then open the note. It records the original question, the assessment at export time and a link to its evidence. After a correction or recheck, export again. To share a note with another investigation, pass that note explicitly with `--context-file`. To disconnect the folder, run setup with `--no-vault`. [Obsidian’s vault guide](https://obsidian.md/help/vault)

### Saved preferences

For an existing installation, inspect the working tree, current checkpoints and any outstanding response before updating. Check that the remote is the expected project. For a clean checkout on main, run

```sh
git -C .z-factor/engine status --short --branch
git -C .z-factor/engine remote get-url origin
./.z-factor/engine/research --progress
```

Keep a copy of any outstanding request and the saved state. If a model or external operation is running, let it finish or check its last effect before retrying.

```sh
git -C .z-factor/engine pull --ff-only origin main
./.z-factor/engine/research --setup --project . --defaults
./.z-factor/engine/research --progress
```

Use the same host selection as before. Keep the engine at its current path. Leave the surrounding project, preferences, `research-runs` and private files in place. Older profiles are read in place. Setup writes the current format when you change a preference.

**Upgrading from X Factor or Project Z?** Keep your checkout and preferences in `.x-factor` or `.project-z`. Substitute the directory you already use for `.x-factor` in these commands. Check the repository URL and any local edits first. For a clean installation from the old official repository on the main branch, run the following from your project. Repeat the setup command with each host you use. It registers `z-factor` and retires a stale `x-factor` or `project-z` link only when it points to this checkout’s missing or empty former skill directory. Existing skills from other checkouts stay in place.

```sh
git -C .x-factor/engine remote set-url origin https://github.com/nazeeh111/Z-Factor.git
git -C .x-factor/engine pull --ff-only origin main
./.x-factor/engine/research --setup --project . --host codex --defaults
```

If several directories contain profiles, setup stops so you can review the two sets of permissions. Opening a run keeps its original objective, attempt budget and pending request when the evidence is unchanged. Use `--trace RUN` to inspect it before authorizing any verifier. The [upgrade replay](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/upgrade.py) exercises the three host registrations in disposable projects.

An older inference that used a conditional premise may need one retest because earlier checkers received only its statement and assumptions. Inspect `./research --trace RUN --impact`. After reviewing the checker, use `./research --retest RUN --claims` to supply the full qualification. This preserves the original submissions and spends no model rounds.

In a new project the first interactive investigation also asks how you want to participate and saves your choice in `.z-factor/preferences.json`. From a subdirectory, setup and new runs use the nearest existing Z-Factor profile, registered project or Git worktree. A nested Git project has its own settings. With no project marker, your working directory becomes the project. In the home directory or filesystem root, use `--setup --project PATH` to choose where to save defaults. One-run flags take precedence over saved choices. When a run supplies a preference flag, any unspecified choice uses its saved value or the default. Unattended runs use the same fallback. Both leave a new profile uninitialized until interactive first use or explicit setup. Ending input during first-use questions cancels the launch before saving a profile. Setup reports the skill path it registered. Rerun setup without the preference flags to keep the saved choices and recognize an existing registration of the same checkout. To update preferences offline, run setup from that checkout again with the flag for the choice you want to change. Existing project instructions, other skills, and active runs retain their settings. If the skill name is already occupied or a preferences file uses an unsupported schema, inspect the existing entry before retrying.

Project setup verifies the local registration and saves your choices. To run research with live inference, use the active model in your coding host or supply a working model command below. Model access and authentication come from that existing setup.

For a [problem folder](problems.md), use `./.z-factor/engine/research --native --problem DIR`. For separate files, start a native investigation with `./.z-factor/engine/research --native --config verifier.json --run research-runs/first --goal-file objective.txt`. The verifier, its working directory, and its evidence files come from the configuration. An explicitly configured model command requires its own transport choice.

## Continue work already in progress

From the project where you installed Z-Factor, list recent investigations. Each entry shows the saved objective and the number of rounds already used.

```sh
./.z-factor/engine/research --progress
```

Use the run path from the listing with `--progress RUN` to inspect its current evidence or `--resume RUN` to continue. If you already have a checkpoint open, you can also supply its `state.json` path.

For a changed research question or a new binding constraint, create a linked investigation with a shared round budget. For additional observations about the same question, attach working notes as described below. [Change the research question](#change-the-research-question)

Keep the original question as the objective. Supply the part a new researcher would otherwise have to reconstruct, such as a calibration log, the assumptions behind a partial proof, or which paper and version you are reproducing. Distinguish measurements and checked results from hypotheses. Cite the files or sources behind them.

```sh
./.z-factor/engine/research --native --goal-file objective.txt --context-file handoff.md --run research-runs/calibration
./.z-factor/engine/research --resume research-runs/calibration --context-file followup.md
```

If the note already describes the question, `./.z-factor/engine/research --native --context-file handoff.md` is enough. Z-Factor asks the model to state its interpretation and continue. Use the first command when the earlier work happened outside Z-Factor. Use the second to update a run, including a later concern about a completed result. Attach a note just to attempt N with `--context-attempt N`. For a quick correction, use `./.z-factor/engine/research --resume RUN --context "The offset was measured before warm-up."` Large files are snapshotted and paged. The model can read their exact contents even after the original changes. Limits are 256 KiB per note and 1 MiB across 16 notes. A context note guides investigation; register the actual files with a verifier when a scientific claim depends on them.

If a correction concerns a single submission, use `python3 .z-factor/engine/zfactor.py context RUN --attempt 2 "Only the second measurement used the old scale."` Unscoped notes can affect all submissions already made. Affected checker results remain available in the source run, with a marker on manuscript and review exports. Peer reuse can resume on a newly checked submission whose request included the note. Determine from the argument and the registered evidence whether the submission resolves the concern. Other submissions remain eligible under their own evidence. Rechecking the old certificate tests its registered inputs again.

To carry a result to another project or Obsidian vault, export a Markdown snapshot to a new file. It records the objective and latest assessment at export time. Its local file link opens the source run state on the same machine, and the link label identifies the attempt. Regenerate the note after an input or verdict changes. Pass the chosen note with `--context-file` to give a new investigation a lead it can check against its own evidence.

```sh
python3 .z-factor/engine/zfactor.py report research-runs/calibration --handoff > calibration-result.md
```

For additional preferences, run `./.z-factor/engine/research --setup --customize`. Effort sets the maximum model rounds. Follow-up scope guides what to try with the remaining rounds if a route stalls. Knowledge settings govern access to prior investigations. [Flags and defaults](../CLI.md)

## Change the research question

When you authorize a new condition or a different objective, start a linked investigation. For example, closing a bridge changes which routes are feasible. Put the complete revised question in a UTF-8 file, or pass its text as the second argument.

```sh
./.z-factor/engine/research --amend research-runs/routes --goal-file route-with-closure.txt
```

The receipt gives the new run directory and a `resume_argv` command. Resume it to start research. The original checkpoint keeps its objective, notes, claims and pending decisions. The successor records the source run, committed attempt count and any outstanding request or decision ID. Its model receives the revised question verbatim. Repeating the same amendment returns the same run.

The default transfers the remaining authorized research rounds to the successor. An outstanding request or decision in a live investigation keeps one round in the source. After cancellation, an explicitly requested successor can use all unspent rounds. Committed attempts still count. Use `--rounds N` to transfer fewer. If you choose to authorize more, `--additional-rounds N` records the extra allowance explicitly. For example, a source with four rounds available and a pending native request can transfer three. An idle source that transfers all its rounds becomes exhausted and retains its committed findings. Each run reports its updated limit. A command driver already running finishes its current drive before the allocation takes the lock.

The successor uses the native host by default and retains participation, follow-up and knowledge preferences. Provide `--config NEW.json` to equip a trusted command model, capabilities or a verifier for the revised question. A supplied verifier checks its own statement by default. For a verifier reviewed against the whole revised question, set `verifier_scope` to `objective` and `verifier_objective` to the exact revised text, including any final line ending. The engine sends that text in each verifier request and checks the configuration on setup and reconfiguration. Run the verifier against a witness that would have passed only under the old conditions. Existing checked results and their supporting files remain accessible through the original run.

## Run a model command

These examples run from the Z-Factor checkout. To use your installed project’s preferences from its root, invoke `./.z-factor/engine/research` with the same arguments.

Put your model command at the end of the research command. Z-Factor sends a UTF-8 prompt on standard input and expects one JSON object on standard output.

```sh
./research "Your research question" --model your-model --your-option value
```

Everything after `--model` is passed as literal command arguments. Put Z-Factor options such as `--goal-file` and `--run` before it. Without an explicit config, relative model paths start from your current directory. With `--config`, they start from the config’s working directory. The command runs with your ordinary user permissions and environment.

## Use a model you already have

With a running Ollama installation and a model already available to it:

```sh
./research "Your research question" --model ollama run YOUR_MODEL --format json --hidethinking
```

Ollama supports piped input and JSON mode. Use a CLI version that supports the flags in `ollama run --help`. [Ollama CLI source](https://github.com/ollama/ollama/blob/main/cmd/cmd.go)

With Simon Willison's LLM and a model already configured under the ID you pass to `-m`:

```sh
./research "Your research question" --model llm prompt -m YOUR_MODEL --no-stream --no-log
```

The model must follow the prompt's JSON instructions. If it supports structured output, you can also pass LLM's `--schema` with a schema that covers the fields required by your run. LLM's `--json` emits its own response envelope. [LLM usage](https://llm.datasette.io/en/latest/usage.html) · [LLM CLI reference](https://llm.datasette.io/en/stable/help.html)

For an API-only model or an imported Python callable, use a small command that reads all of stdin, calls your model and writes its response object to stdout. If your client returns an envelope, extract the model's answer before writing it. The wrapper owns model selection and credentials.

## Set up the checks

The prompt carries the objective, instructions, previous findings and any configured tools. The response includes `strategy`, `claim` and the research fields requested in that round. Z-Factor supplies the request ID. Write diagnostics to stderr and keep stdout to a single JSON object of at most 1 MiB.

A plain command gets the regular research workflow, including live intake for open questions. A model without access to live sources can report the limits in its intake. A submitted claim can only be marked verified by a trusted checker. Try the [included route checker](../examples/plug-in/README.md) with your configured model:

```sh
demo=examples/plug-in
./research \
  --goal-file "$demo/objective.txt" \
  --config "$demo/config.json" \
  --model your-model
```

This keeps the example's checker, search tool, timeout and working directory. Omit `--model your-model` to replay the reference run offline. For your own problem, register its inputs and checker in a [project config](../CLI.md#standalone-models-and-project-tools). To save a model command, set `prompt_model` to its argv list. The original `model` config entry uses the JSON packet protocol with an explicit request ID.

## Use a proof-producing model with Lean

A model such as Leanstral can propose a Lean term or tactic proof. Lean checks that proposal against the theorem in your project. Keep the exact reviewed theorem, its imports and the toolchain pinned. Have the model adapter return the proposed proof in the research response’s `certificate` field. A project checker elaborates it against the original declaration, rejects admissions and checks the theorem’s axiom dependencies. Declare the checker and proof inputs in `evidence_files`. A restricted lemma gets a scoped verdict. [Lean proof validation](https://lean-lang.org/doc/reference/latest/ValidatingProofs/) · [Leanstral model card](https://huggingface.co/mistralai/Leanstral-1.5-119B-A6B)

For iterative proving, expose the project compiler as a local capability. Return the relevant compiler diagnostic so the model can revise its next proposal. Keep a separate final check of the exact target. The [included proof example](../examples/passes/README.md) exercises this boundary with a small term vocabulary. Its accepted terms establish the chessboard theorem. A project accepting general tactic scripts needs a checker and execution environment appropriate to those scripts. The example does not benchmark a particular model's ability to generate proofs.

For a proof across several files, [the small-residue replay](https://github.com/nazeeh111/Z-Factor/blob/main/evaluation/frontiers/eliahou/README.md#verification) checks a mathlib argument in a fresh directory and registers its inputs. The original proof remains in history if a new hypothesis invalidates the evidence.

## Resume a run

```sh
./research --resume research-runs/YOUR_RUN
```

Use the run directory printed when research starts. Z-Factor retains malformed responses as unresolved rounds. If the command times out, exits with status 75, or the terminal interrupts it, the pending request remains available for retry. A saved submission can resume directly at its independent check. If your model command wrote a newer candidate before stopping, it can recheck the named output against the pending objective and submit it with the recovered request. A file left on disk has no established scientific status until checked. A live research packet whose intake has expired is refreshed before continuing.

Large tool results stay in the run history. Later prompts show a preview and page count for those results. Use the read tool named in `recorded_observations.tool` with `{"attempt": 1, "page": 2}` to inspect the exact JSON text for that page. Use `{"catalog_page": 2}` to find older tool attempts. Page and attempt numbers start at one. A read uses one research round and returns existing tool data as an unresolved observation.

A fresh model can search the same investigation through `recorded_attempts.tool`. For example, send `{"records_page": 1, "search": "finite-size cutoff"}` to that tool, then `{"attempt": 3, "page": 1, "record": "attempt"}` for the matching decision and effective check, or `{"attempt": 3, "page": 1, "record": "certificate"}` for its original certificate. The catalog labels historical findings. The explicit attempt view checks its registered inputs again. The first certificate page includes its effective checker assessment and the original assessment when they differ. Longer explanations are marked as previews. Join the ordered `json_text` pages to reconstruct a large record. Each read uses one ordinary research round.
