"""Dependency checks for the existing attempt ledger. Reading a trace never runs a command."""
import hashlib
import json
from pathlib import Path

from integrations import attribution, observations, user_context


def validate_groups(config):
    groups = config.get("evidence_groups")
    if "evidence_groups" not in config:
        return
    # The trusted common manifest (including verifier code and controls) is never narrowed.
    if (not config.get("verifier") or not isinstance(config.get("evidence_files"), list)
            or not config["evidence_files"] or not isinstance(groups, dict)
            or not groups or any(not key.strip() or not isinstance(files, list) or not files
                or any(not isinstance(name, str) or not name or Path(name).is_absolute() or ".." in Path(name).parts
                       for name in files) for key, files in groups.items())):
        raise ValueError("evidence_groups needs common evidence_files and named lists of local verifier inputs")


def all_files(config):
    common = config.get("evidence_files", [])
    if not config.get("evidence_groups"):
        return common
    return list(dict.fromkeys(common + [name for group in config["evidence_groups"].values() for name in group]))


def files(config, response):
    common = config.get("evidence_files", [])
    groups = config.get("evidence_groups")
    if not groups:
        return common
    cert = response.get("certificate")
    group = cert.get("evidence_group") if isinstance(cert, dict) else None
    if not isinstance(group, str) or group not in groups:
        raise ValueError("The certificate must select a registered evidence_group.")
    # Calibration is part of the verdict. A control can use a different group.
    return all_files(config) if config.get("verifier_controls") else list(dict.fromkeys(common + groups[group]))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def claim_digest(response, check):
    """A stable link from a dependent verdict to a version of a supporting attempt."""
    import xfactor
    link = [response["request_id"], response["certificate"], xfactor.scientific_fields(check)]
    if check["status"] == "conditional":
        # Older dependent checks never received this part of the premise.
        # Retest those inferences once, leaving the original receipts intact.
        link.append("premises.detail")
    return digest(link)


def _parents(config, response, before):
    if "depends_on" not in response:
        return ()
    refs = response["depends_on"]
    if (not isinstance(refs, list) or not refs or len(refs) > 64
            or any(type(i) is not int or not 1 <= i < before for i in refs) or len(set(refs)) != len(refs)
            or response.get("certificate") is None or "tool_call" in response or not config.get("evidence_files")):
        raise ValueError("depends_on requires distinct earlier checked attempt numbers and a registered certificate")
    return sorted(refs)


def dependencies(state, response, *, before=None, snapshots=None):
    """Check ancestors in depth-first order. Every link must point strictly backwards."""
    if "depends_on" not in response:
        return {}
    import xfactor
    history = state["history"]
    if before is None:
        before = next((i for i, entry in enumerate(history, 1)
                       if entry["response"]["request_id"] == response["request_id"]), len(history) + 1)
    refs = _parents(state["config"], response, before)
    if snapshots is None:
        snapshots = {}
    # Peer queries can visit many ledgers. Keep one ledger by identity so that
    # even two short-lived peers with reused Python IDs cannot share verdicts.
    cache = snapshots.get("support")
    revision = (len(history), len(state.get("rechecks", [])), len(state.get("user_context", [])),
                len(state.get("configuration_history", [])))
    if cache is None or cache[0] is not state or cache[1] != revision:
        cache = snapshots["support"] = (state, revision, xfactor.attempt_checks(state, snapshots), {}, {})
    _, _, lookup, checked, failed = cache
    for parent in refs:
        stack = [parent]
        try:
            while stack:
                i = stack[-1]
                if i in failed:
                    raise ValueError(failed[i])
                if i in checked:
                    stack.pop()
                    continue
                entry = history[i-1]["response"]
                check, owner = lookup(i)
                if (owner is not state or user_context.affects(state, i) or entry.get("certificate") is None
                        or check.get("status") not in ("verified", "partial", "conditional")
                        or not isinstance(check.get("verified_claim"), str) or not check["verified_claim"].strip()
                        or (check["status"] == "conditional" and not observations.usable_premises(check.get("assumptions")))
                        or not check.get("evidence_sha256")
                        or set(files(state["config"], entry)) != check["evidence_sha256"].keys()):
                    raise ValueError(f"depends_on attempt {i} needs a current checked claim")
                earlier = _parents(state["config"], entry, i)
                missing = next((n for n in earlier if n not in checked), None)
                if missing is not None:
                    stack.append(missing)
                    continue
                if {str(n):checked[n] for n in earlier} != check.get("dependency_sha256", {}):
                    raise ValueError(f"depends_on attempt {i} has changed premises")
                if xfactor.current_inputs(check, state, snapshots) is not check:
                    raise ValueError(f"depends_on attempt {i} has stale evidence")
                checked[i] = claim_digest(entry, check)
                stack.pop()
        except ValueError as error:
            # Only the active path depends on this failure. Unvisited siblings
            # must be checked independently, even inside this same read.
            failed.update((i, str(error)) for i in stack)
            raise
    return {str(i):checked[i] for i in refs}


def dependency_error(state, check, snapshots, response=None, *, before=None):
    pins = check.get("dependency_sha256")
    if response is not None:
        refs = response.get("depends_on", [])
        if (not isinstance(refs, list) or any(type(n) is not int for n in refs)
                or not isinstance(pins or {}, dict) or len(refs) != len(pins or {})
                or {str(n) for n in refs} != set(pins or {})):
            return "The declared supporting attempts do not match the saved evidence."
    if pins is None:
        return None
    if not isinstance(pins, dict) or not pins or not state.get("history"):
        return "The supporting attempts are unavailable."
    try:
        refs = [int(n) for n in pins]
        latest = (dependencies(state, response, before=before, snapshots=snapshots) if response is not None else
                  dependencies(state, {"depends_on": refs, "certificate": True},
                               before=len(state["history"]) + 1, snapshots=snapshots))
        if latest != pins:
            return "A supporting claim or its evidence changed."
    except (ValueError, TypeError, KeyError, RecursionError) as error:
        return str(error)
    return None


def ancestors(state, response):
    """Return a topologically ordered closure of the earlier submissions."""
    pending = list(response.get("depends_on", []))
    found = set()
    while pending:
        number = pending.pop()
        if number not in found:
            if type(number) is not int or not 1 <= number <= len(state["history"]):
                raise ValueError("Invalid supporting attempt number")
            found.add(number)
            pending.extend(state["history"][number - 1]["response"].get("depends_on", []))
    return sorted(found)


def selection(state, attempt):
    """Resolve a request before running a checker. Keep dependency order and reject forward edges."""
    history = state["history"]
    if attempt is None:
        return range(1, len(history)+1)
    if type(attempt) is not int or not 1 <= attempt <= len(history):
        raise ValueError("Choose an existing certificate attempt.")
    todo, selected = [attempt], set()
    while todo:
        number = todo.pop()
        if number in selected:
            continue
        entry = history[number-1]
        reply = entry["response"]
        if ("tool_call" in reply or reply.get("certificate") is None or entry["check"].get("research_checkpoint")):
            raise ValueError(f"Attempt {number} is not a certificate.")
        todo.extend(_parents(state["config"], reply, number))
        selected.add(number)
    return sorted(selected)


def rows(state, *, project=True, snapshots=None, attempt=None):
    import xfactor
    if snapshots is None:
        snapshots = {}
    revision = -1
    if project:
        reports = attribution.assessments(state)
    for number in selection(state, attempt):
        entry = state["history"][number-1]
        if revision != len(state.get("rechecks", [])):
            # A verifier may have changed files or superseded any earlier
            # result since this iterator yielded. Discard both views.
            snapshots.clear()
            revision = len(state.get("rechecks", []))
            lookup = xfactor.attempt_checks(state, snapshots)
        reply = entry["response"]
        if ("tool_call" in reply or entry["check"].get("research_checkpoint")
                or reply.get("certificate") is None):
            continue
        check, owner, locator = lookup(number, locate=True)
        parents = reply.get("depends_on", [])
        error = dependency_error(state, check, snapshots, reply, before=number)
        diagnostic = None
        if user_context.affects(state, number):
            status = "disputed"
        elif owner is not state or not check.get("evidence_sha256"):
            status = "unregistered"
        elif error:
            status = "blocked"
        elif set(files(state["config"], reply)) != check["evidence_sha256"].keys():
            status = "stale"
            error = "The registered evidence manifest changed."
        elif (current := xfactor.current_inputs(check, state, snapshots)) is not check:
            status = "stale"
            diagnostic = current
            error = current["detail"]
        elif check["status"] == "unresolved":
            status = "unresolved"
        else:
            status = "current"
        if not project:
            yield dict(attempt=number, state=status, depends_on=parents)
            continue
        row = dict(attempt=number, request_id=reply.get("request_id"), state=status, depends_on=parents,
                   status=check["status"],
                   statement=check.get("verified_claim"), assumptions=check.get("assumptions", []),
                   sources=reply.get("sources", []), evidence_sha256=check.get("evidence_sha256", {}),
                   certificate_sha256=digest(reply["certificate"]))
        if check["status"] == "conditional":
            row["detail"] = check["detail"]
            if not observations.usable_premises(check.get("assumptions")):
                row["assumptions_unrecorded"] = True
        if locator and "recheck" in locator:
            row["recheck"] = locator["recheck"]
        if "request_id" in reply and check.get("verified_claim"):
            row["claim_sha256"] = claim_digest(reply, check)
        if "verifier_scope" in check:
            row["verifier_scope"] = check["verifier_scope"]
        if metric := xfactor.checked_metric(check):
            row["progress_metric"] = metric
        if "dependency_sha256" in check:
            row["dependency_sha256"] = check["dependency_sha256"]
        if error:
            row["reason"] = error
        if diagnostic and "changed_inputs" in diagnostic:
            row["changed_inputs"] = diagnostic["changed_inputs"]
            row["changed_input_count"] = diagnostic["changed_input_count"]
        if status == "current":
            assessment = attribution.for_finding(state, check, number, reports=reports)
            if assessment:
                row["prior_work"] = assessment
        yield row


def trace(state, rechecked=(), *, root=None, attempt=None):
    result = dict(objective=state["objective"], remaining=state["steps"] - len(state["history"]),
                  rechecked=list(rechecked), findings=list(rows(state, attempt=attempt)))
    if attempt is not None:
        result["target_attempt"] = attempt
    # A later source outside the proof can still imply this result.
    assessments = [dict(assessment, attempt=i)
                   for i, entry in enumerate(state["history"], 1)
                   if (assessment := entry.get("research", {}).get("assessment")) and assessment.get("sources")]
    if assessments:
        for report in assessments:
            if user_context.affects(state, report["attempt"]):
                report["later_researcher_context"] = True
        result["source_assessments"] = assessments
    if state["config"].get("sources"):
        result["objective_sources"] = state["config"]["sources"]
    if root is not None and state["config"].get("verifier"):
        # No environment, adapter credentials or untrusted command text in the instructions.
        result["retest_argv"] = [str(Path(__file__).resolve().parents[1]/"research"), "--retest", str(root), "--all"]
        if attempt is not None:
            result["retest_argv"].extend(["--attempt", str(attempt)])
    return result


def claims(full):
    """Current statements and their scope, with the full trace available by attempt."""
    counts, active = {}, []
    receipts = {"request_id", "certificate_sha256", "claim_sha256", "evidence_sha256", "dependency_sha256"}
    for row in full["findings"]:
        status = row["state"]
        counts[status] = counts.get(status, 0) + 1
        if status == "current":
            active.append({k: v for k, v in row.items() if k not in receipts})
    return dict(full, counts=counts, findings=active)


def impact(state, rechecked=(), *, attempt=None):
    """Summarize the live repair work without issuing verdicts or writing a cache."""
    import xfactor
    counts, pending = {}, []
    snapshots = {}
    lookup = xfactor.attempt_checks(state)
    for row in rows(state, project=False, snapshots=snapshots, attempt=attempt):
        status = row["state"]
        counts[status] = counts.get(status, 0) + 1
        if status == "current":
            continue
        number = row["attempt"]
        check, owner = lookup(number)
        pending.append(row)
        if owner is not state:
            continue
        # Several input files may have changed even when the first stale
        # premise blocks this check. Never read a path outside its active group.
        response = state["history"][number-1]["response"]
        evidence = check.get("evidence_sha256", {})
        if evidence:
            registered = set(files(state["config"], response))
            if evidence.keys() != registered:
                row["manifest_changed"] = True
            changed, unavailable = [], []
            for name in sorted(registered.intersection(evidence)):
                single = {"evidence_sha256": {name: evidence[name]}}
                current = xfactor.current_inputs(single, state, snapshots)
                if current is not single:
                    changed.append(name)
                    if "changed_inputs" not in current:
                        unavailable.append(name)
            if changed:
                row["changed_inputs"] = changed
            if unavailable:
                row["unavailable_inputs"] = unavailable
        if row["depends_on"]:
            invalid = []
            pins = check.get("dependency_sha256")
            for parent in row["depends_on"]:
                # Check every incoming edge, including a still-valid premise
                # whose receipt has changed since this conclusion was checked.
                premise = {"depends_on": [parent], "certificate": True}
                try:
                    actual = dependencies(state, premise, before=number, snapshots=snapshots)
                    if isinstance(pins, dict) and pins.get(str(parent)) == actual[str(parent)]:
                        continue
                except ValueError:
                    pass
                invalid.append(parent)
            if invalid:
                row["invalidated_by"] = invalid
    result = dict(remaining=state["steps"]-len(state["history"]), counts=counts,
                  rechecked=list(rechecked), noncurrent=pending)
    if attempt is not None:
        result["target_attempt"] = attempt
    return result


def retest(root, state, *, fresh, compact=False, attempt=None):
    """Recompute in submission order. Commit each finished check before spending more."""
    import xfactor
    if xfactor.has_checkpoint(root, state):
        raise ValueError("Finish the saved response before retesting.")
    if not state["config"].get("verifier"):
        raise ValueError("Retesting requires the original trusted verifier.")
    checked = []
    unavailable = []
    snapshots = {}
    for row in rows(state, project=False, snapshots=snapshots, attempt=attempt):
        number = row["attempt"]
        if row["state"] == "disputed":
            continue
        if row["state"] == "unregistered":
            # No drift detection is possible here. Only explicitly re-run the
            # same checker. A replaced authority or interrupted premise needs review.
            saved, owner = xfactor.attempt_checks(state)(number)
            if (not fresh or owner is not state or saved.get("needs_recheck")
                    or all_files(state["config"])):
                continue
        if row["state"] not in {"stale", "blocked"} and not fresh:
            continue
        candidate = state["history"][number - 1]["response"]
        if row["depends_on"]:
            # A changed but valid premise needs a new check. An unsupported
            # premise must first be repaired. The verifier itself reads afresh.
            try:
                dependencies(state, candidate, before=number, snapshots=snapshots)
            except ValueError:
                continue
        if xfactor.honour_cancellation(root, state):
            break
        try:
            xfactor.recheck_attempt(root, state, number, candidate)
        except xfactor.UnavailableInput:
            # No verifier ran. Keep the original receipt, block its dependents,
            # and let unrelated evidence groups complete in this same pass.
            unavailable.append(number)
            continue
        checked.append(number)
    result = (impact(state, checked, attempt=attempt) if compact else
              trace(state, checked, root=root, attempt=attempt))
    if unavailable:
        result["unavailable"] = unavailable
    return result


def require_conditions(check, inputs):
    """A conclusion using a conditional premise must explicitly carry its conditions."""
    if check["status"] == "unresolved":
        return check
    conditions = [p["assumptions"] for p in inputs.values() if p["status"] == "conditional"]
    if not conditions:
        return check

    def parts(value):
        return {digest(item) for item in (value if isinstance(value, list) else [value])}

    if (check["status"] == "conditional" and observations.usable_premises(check.get("assumptions"))
            and all(parts(condition) <= parts(check["assumptions"]) for condition in conditions)):
        return check
    return dict(status="unresolved", detail="The checker omitted conditions of a supporting claim. "
                "Carry the assumptions in a conditional verdict or establish the claim independently.")


def premises(state, dependencies, snapshots=None):
    """Give the trusted checker the exact statements it may use, never the proposer's prose."""
    import xfactor
    lookup = xfactor.attempt_checks(state, snapshots)
    fields = ("status", "verified_claim", "assumptions", "verifier_scope")
    result = {}
    for key in dependencies:
        check, _ = lookup(int(key))
        result[key] = {f: check[f] for f in fields if f in check}
        if check["status"] == "conditional":
            result[key]["detail"] = check["detail"]
    return result
