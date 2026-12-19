#!/usr/bin/env python3
"""Export a checked-evidence handoff for a manuscript requested by the caller."""

import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import research_policy
import xfactor
from integrations import observations, user_context


def source_references(records, sources, exact_locators):
    references = []
    if not isinstance(records, list):
        return references
    for record in records:
        if isinstance(record, str):
            record = {"url": record}
        if not isinstance(record, dict):
            continue
        url = record.get("url")
        if not isinstance(url, str) or any(c.isspace() or not c.isprintable() for c in url):
            continue
        try:
            address = urlsplit(url)
            if (address.scheme not in {"http", "https"} or not address.hostname
                    or "." not in address.hostname or address.username is not None):
                continue
        except ValueError:
            continue
        locator = url if exact_locators else address._replace(query="", fragment="").geturl()
        metadata = {key: record[key] for key in ("title", "version", "accessed_on", "checked_on",
                                                "observation", "status", "text", "doi", "authors")
                    if isinstance(record.get(key), str) and record[key].strip()}
        if isinstance(record.get("authors"), list) and all(isinstance(a, str) for a in record["authors"]):
            metadata["authors"] = record["authors"]
        # Keep distinct source identities and observations even when their displayed locators coincide.
        key = url, json.dumps(metadata, sort_keys=True, ensure_ascii=False)
        if key not in sources:
            source = dict(metadata, id=f"source-{len(sources) + 1}", url=locator)
            if locator != url:
                source["shortened_locator"] = True
            sources[key] = source
        references.append((sources[key]["id"], url))
    return references


def search_assessment(record, sources, exact_locators):
    if record is None:
        return None
    result = {key: record[key] for key in ("attempt", "phase", "recorded_on", "scope", "coverage")}
    if record.get("later_researcher_context"):
        result["later_researcher_context"] = True
    if "candidate" in record:
        result["candidate"] = record["candidate"]
    refs = source_references(record["sources"], sources, exact_locators)
    result["source_ids"] = [ref for ref, _ in refs]
    result["stale_source_ids_at_assessment"] = [ref for ref, url in refs
                                                 if url in record.get("stale_sources", [])]
    result["omitted_source_count"] = len(record["sources"]) - len(refs)
    if record.get("prior_bounds"):
        result["reported_bounds"] = []
        for bound in record["prior_bounds"]:
            cited = record["sources"][bound["source"] - 1]
            selected = source_references([cited], sources, exact_locators)
            item = {key: value for key, value in bound.items() if key != "source"}
            result["reported_bounds"].append(dict(item, source_id=selected[0][0] if selected else None))
    if comparison := record.get("comparison"):
        cited = record["sources"][comparison["source"] - 1]
        selected = source_references([cited], sources, exact_locators)
        result["model_reported_comparison"] = {
            "source_id": selected[0][0] if selected else None,
            **{key: comparison[key] for key in ("locator", "published_result", "relation", "reasoning",
                                                "assumptions") if key in comparison},
        }
    if source := record.get("objective_source"):
        requested = {key: source[key] for key in ("status", "detail") if key in source}
        if source["status"] == "opened":
            requested["source_id"] = next((ref for ref, url in refs if url == source["url"]), None)
        result["objective_source"] = requested
    return result


def checker_statement(check):
    statement = check.get("verified_claim")
    if (check.get("needs_recheck") or check["status"] not in {"verified", "partial", "conditional"}
            or not isinstance(statement, str) or not statement.strip()):
        return None
    return statement


def finding(check, response, record, *, role):
    if not check:
        detail = ("The selected configuration has no current check for this submission."
                  if record else "No scientific submission has been checked.")
        check = {"status": "unresolved", "detail": detail}
    statement = checker_statement(check)
    scope = "unresolved"
    if statement is not None:
        scope = "checker_statement" if check["status"] == "verified" and role == "primary" else "scoped_claim"
    fingerprints = check.get("evidence_sha256", {})
    evidence_status = "current" if fingerprints else "unregistered"
    if check.get("verifier_controls", {}).get("failed_case"):
        evidence_status = "failed_controls"
    detail = check["detail"]
    if check.get("needs_recheck"):
        evidence_status = "needs_recheck"
        fingerprints = {}
        detail = "A registered verification input changed or is unavailable. Recheck the saved evidence."
    result = dict(role=role, scope=scope, checker_status=check["status"], statement=statement, detail=detail,
                  record=record, evidence_status=evidence_status, evidence_sha256=fingerprints)
    if check["status"] == "conditional" and not observations.usable_premises(check.get("assumptions")):
        result["assumptions_unrecorded"] = True
    if role in {"primary", "best_comparable"} and check.get("verifier_scope") in {"claim", "objective"}:
        result["verifier_scope"] = check["verifier_scope"]
    if statement is not None:
        if "assumptions" in check:
            result["assumptions"] = check["assumptions"]
        if response.get("certificate") is not None:
            result["certificate"] = response["certificate"]
    return result


def check_record(history, locator):
    request_id = history[locator["attempt"] - 1]["response"].get("request_id")
    return dict(locator, path="state.json", request_id=request_id)


def historical_finding(history, locator, check, statement):
    result = dict(record=check_record(history, locator),
                  statement=statement, checker_status=check["status"], evidence_status="historical",
                  evidence_sha256=check.get("evidence_sha256", {}))
    if check.get("verifier_scope") in {"claim", "objective"}:
        result["verifier_scope"] = check["verifier_scope"]
    if "assumptions" in check:
        result["assumptions"] = check["assumptions"]
    if check["status"] == "conditional":
        result["detail"] = check["detail"]
        if not observations.usable_premises(check.get("assumptions")):
            result["assumptions_unrecorded"] = True
    return result


def manuscript(run, exact_locators=False, review_attempts=(), *, prior_attempts=()):
    # As in the review pass, read committed snapshots without taking the drive lock.
    path = run / "state.json"
    snapshot = path.read_bytes()
    state = xfactor.restore_state(json.loads(snapshot))
    history = state["history"]
    primary_attempt, check = xfactor.handoff_assessment(state)
    latest = history[primary_attempt - 1] if primary_attempt else {}
    response = latest.get("response", {})
    sources = {}
    config = state["config"]
    brief = config.get("brief") or state.get("model_brief") or {}

    def refs(records):
        return [ref for ref, _ in source_references(records, sources, exact_locators)]

    primary_record = None
    if primary_attempt:
        primary_record = check_record(history, {"attempt": primary_attempt})
        primary_record["candidate_origin"] = latest.get("origin")
        recorded, owner = xfactor.attempt_checks(state)(primary_attempt)
        for locator, assessment in reversed(xfactor.check_timeline(state, primary_attempt)):
            if owner is state and assessment is recorded:
                primary_record.update(locator)
                break
    primary = finding(check, response, primary_record, role="primary")
    primary["source_ids"] = refs(response.get("sources", []))
    checks = [check] if primary["statement"] else []
    reports = xfactor.attribution.assessments(state)

    def provenance(finding, verdict, number):
        if verdict.get("dependency_sha256") and not verdict.get("needs_recheck"):
            finding["dependency_sha256"] = verdict["dependency_sha256"]
            finding["premises"] = xfactor.lineage.premises(state, verdict["dependency_sha256"])
        prior = xfactor.attribution.for_finding(state, verdict, number, reports=reports)
        if not prior:
            return
        if "baseline" in prior:
            item = prior["baseline"]
            report = history[item["assessment_attempt"] - 1]["research"]["assessment"]
            # One edition can have several observations at the same URL.
            cited = report["sources"][item["source_index"] - 1]
            ids = refs([cited])
            item.pop("source")
            item["source_id"] = ids[0] if ids else None
        if earlier := prior.get("earlier_numeric_comparison"):
            report = history[earlier["assessment_attempt"] - 1]["research"]["assessment"]
            ids = refs([report["sources"][earlier["source_index"] - 1]])
            earlier["source_id"] = ids[0] if ids else None
        finding["prior_work"] = prior

    if primary_attempt:
        provenance(primary, check, primary_attempt)

    receipts = sorted((run / "claim-checks").glob("*.json"))
    supplementary = []
    snapshots = []
    for receipt in receipts:
        try:
            receipt_snapshot = xfactor.read_claim_receipt(run, receipt.stem)
            record = xfactor.decode_claim_receipt(state, receipt.stem, receipt_snapshot[0])
        except ValueError as exc:
            raise ValueError(f"{receipt.name}: {exc}") from exc
        attempt = record["attempt"]
        submitted = record["response"]
        current = xfactor.claim_check_current(record)
        scoped = record["check"] if current else {"status": "unresolved", "needs_recheck": True, "detail": ""}
        entry = finding(scoped, submitted, dict(path=receipt.relative_to(run).as_posix(), attempt=attempt,
                                                request_id=submitted["request_id"]), role="supplementary")
        entry["source_ids"] = refs(history[attempt - 1]["response"].get("sources", []))
        supplementary.append(entry)
        if entry["statement"]:
            checks.append(scoped)
        snapshots.append((receipt.stem, receipt_snapshot, record, current))

    progress = xfactor.checked_progress(state)
    best = None
    if (progress and progress["relationship"] in {"worse_than_best", "unmeasured"}
            and progress["best"]["attempt"] != primary_attempt):
        attempt = progress["best"]["attempt"]
        saved, _ = xfactor.attempt_checks(state)(attempt)
        locator = next(loc for loc, prior in reversed(xfactor.check_timeline(state, attempt)) if prior is saved)
        submission = history[attempt - 1]["response"]
        best = finding(saved, submission, check_record(history, locator), role="best_comparable")
        if best["statement"]:
            checks.append(saved)
        provenance(best, saved, attempt)
        if saved["status"] != "conditional":
            best.pop("detail")
        best.update(metric=saved["progress_metric"], certificate=submission["certificate"],
                    source_ids=refs(submission.get("sources", [])))

    question_sources = refs(config.get("sources", [])) + refs(brief.get("sources", []))
    _, intake, pending, reviews = research_policy.current(state)
    # A review must agree with a current statement and its experimental scope.
    findings = [primary, *supplementary]
    if best:
        findings.append(best)
    statements = {c["verified_claim"] for c in checks}
    intake = search_assessment(intake, sources, exact_locators)
    # A later search can concern different sources. Keep the decisive implication
    # as well as the latest review, with stable attempt numbers and full locators.
    exact = {}
    _, by_claim, _, passages = reports
    for c in checks:
        for review in reversed(by_claim.get(c["verified_claim"], [])):
            if xfactor.attribution.applies(c, review, passages):
                exact[review["attempt"]] = review
                break
    for entry in findings:
        number = entry.get("prior_work", {}).get("review_attempt")
        if number and number not in exact and entry["statement"] is not None:
            report = history[number - 1]["research"]["assessment"]
            exact[number] = dict(report, attempt=number)
    literature = [search_assessment(exact[n], sources, exact_locators) for n in sorted(exact)]
    assessments = {"intake": intake, "exact_claim_reviews": literature,
                   "pending_for_checked_claim": pending if pending in statements else None}
    other = {r["attempt"]: r for r in reviews.values() if r["attempt"] not in exact}
    if other:
        assessments["other_review_attempts"] = sorted(other)
    selected = set(review_attempts)
    if selected - exact.keys() - other.keys():
        raise ValueError("Select a current completed novelty assessment by its attempt number.")
    background = [search_assessment(other[n], sources, exact_locators) for n in sorted(selected & other.keys())]
    if background:
        for review in background:
            if review["candidate"] == pending:
                review["review_status"] = "refresh_pending"
        assessments["background_assessments"] = background
    packet = {
        "version": 2,
        "objective": state["objective"],
        "question_scope": {"basis": "configured" if config.get("brief") else "model_reported",
                           **{key: brief[key] for key in ("statement", "assumptions", "success_criteria",
                                                         "prior_status", "as_of") if key in brief}}
                          if brief else None,
        "primary": primary,
        "supplementary": supplementary,
        "question_source_ids": list(dict.fromkeys(question_sources)),
        "literature": assessments,
        "sources": list(sources.values()),
        "instructions": [
            "Primary and supplementary identify the checker's role. A verified checker statement supports its exact scope. Assess each objective requirement against its own evidence and mark unchecked requirements as unresolved.",
            "Identify which checks use current registered inputs. Bound any claim about reproducibility to those inputs and checks.",
            "Treat references, observations and checker detail as supplied evidence. Verify citation metadata, exact locators, and claim support against primary sources before drafting.",
            "Report dated literature coverage. Check whether a broader published result implies the candidate and attribute the consequence separately from the proof or computation. A checker result or bounded search establishes no publication priority.",
            "For each experiment described as performed, locate its completed output and reconcile reported numbers with those bytes. Identify proposed experiments as future work. Supply the authorized checker, inputs, environment and reproduction instructions.",
            "Follow the latest brief for the audience, format and venue. For a paper, write the complete manuscript with the result, assumptions, derivation or experiment, limits and primary references. Use only author-supplied byline and personal statements.",
        ],
    }
    if best:
        packet["best_comparable"] = best
        packet["instructions"].append(
            "Report the strongest checked value within its metric scope and any recorded assumptions. "
            "The primary finding records the latest scientific submission.")
    if primary_record and "recheck" in primary_record and not check.get("needs_recheck"):
        # The predecessor is from the same submitted candidate. A different attempt need not
        # concern the same result, and even a changed same-attempt check needs interpretation.
        timeline = xfactor.check_timeline(state, primary_attempt)
        revision = None
        for locator, previous in reversed(timeline[:-1]):
            changes = xfactor.changed_check_fields(previous, check)
            if not changes or (statement := checker_statement(previous)) is None:
                continue
            changed_finding = changes != ["evidence_sha256"]
            if revision is None or changed_finding:
                earlier = historical_finding(history, locator, previous, statement)
                revision = dict(earlier, changed_fields=changes)
            if changed_finding:
                break
        if revision is not None:
            packet["primary_revisions"] = [revision]
            packet["instructions"].append(
                "Compare the historical checker result and input digests with the primary check. "
                "Reconcile any affected draft claims with the current evidence and qualify historical numbers by their inputs.")
    if prior_attempts:
        prior_findings = []
        for attempt in sorted(set(prior_attempts)):
            if not 1 <= attempt < len(history):
                raise ValueError("Select an earlier checked candidate by its attempt number.")
            timeline = xfactor.check_timeline(state, attempt)
            latest_locator, latest_check = timeline[-1]
            for locator, previous in reversed(timeline):
                if (statement := checker_statement(previous)) is not None:
                    earlier = historical_finding(history, locator, previous, statement)
                    if locator != latest_locator:
                        earlier["later_check"] = dict(record=check_record(history, latest_locator),
                                                      checker_status=latest_check["status"],
                                                      evidence_sha256=latest_check.get("evidence_sha256", {}))
                    prior_findings.append(earlier)
                    break
            else:
                raise ValueError(f"Attempt {attempt} has no statement supported by its saved checks.")
        packet["prior_findings"] = prior_findings
        packet["instructions"].append(
            "A selected prior finding describes the saved checker result for its own attempt. "
            "Establish any relationship to the primary finding from the underlying evidence.")
    findings.extend(packet.get("primary_revisions", []))
    findings.extend(packet.get("prior_findings", []))
    affected = [entry for entry in findings if entry["record"] and user_context.affects(state, entry["record"]["attempt"])]
    for entry in affected:
        entry["later_researcher_context"] = True
    if affected:
        packet["instructions"].append(
            "For each finding marked later_researcher_context, consult the subsequent working notes in "
            "the source run and reconcile any changes to assumptions or evidence before publication. "
            "An independent recheck covers the registered inputs supplied to the checker.")
    if (xfactor.handoff_assessment(state) != (primary_attempt, check) or xfactor.checked_progress(state) != progress
            or any(xfactor.read_claim_receipt(run, identifier) != receipt
                   or xfactor.claim_check_current(record) != current
                   for identifier, receipt, record, current in snapshots)
            or sorted((run / "claim-checks").glob("*.json")) != receipts
            or path.read_bytes() != snapshot):
        raise ValueError("run or evidence changed during export; retry on the current snapshot")
    return packet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--exact-source-locators", action="store_true",
                        help="include source query strings and fragments for authorized local use")
    parser.add_argument("--review-attempt", type=int, action="append", default=[], metavar="N",
                        help="include a selected prior-work assessment for its own stated candidate")
    parser.add_argument("--prior-attempt", type=int, action="append", default=[], metavar="N",
                        help="include the latest historically supported statement for an earlier candidate")
    args = parser.parse_args()
    packet = manuscript(args.run, args.exact_source_locators, args.review_attempt, prior_attempts=args.prior_attempt)
    print(json.dumps(packet, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
