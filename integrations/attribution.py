"""Separate verified arithmetic, source implications and the time of discovery."""
from fractions import Fraction
import json
from math import ceil, floor


def exact(value):
    if type(value) is int:
        return value
    if isinstance(value, dict) and value.keys() == {"numerator", "denominator"}:
        n, d = value["numerator"], value["denominator"]
        if type(n) is int and type(d) is int and d > 0:
            return Fraction(n, d)
    return None


def metric(value):
    if not isinstance(value, dict):
        return False
    fields = {"name", "scope", "direction", "value"}
    if "integer_bound" in value:
        if (value.get("direction"), value["integer_bound"]) not in (("min", "upper"), ("max", "lower")):
            return False
        fields.add("integer_bound")
    return (value.keys() == fields
            and all(isinstance(value[k], str) and value[k].strip() and len(value[k]) <= size
                    for k, size in (("name", 120), ("scope", 500)))
            and value["direction"] in ("min", "max") and exact(value["value"]) is not None)


def strength(value, integer_bound=None):
    """Project an inclusive rational bound onto a verifier-declared integer target."""
    number = exact(value)
    if integer_bound == "upper":
        return floor(number)
    if integer_bound == "lower":
        return ceil(number)
    return number


def premise_key(value):
    """Keep types, list order and names, including nested settings in conditional checks."""
    from integrations.observations import usable_premises
    if not isinstance(value, (list, dict)) or len(value) > 32:
        return None
    if value != [] and not usable_premises(value):
        return None
    if isinstance(value, list) and any(isinstance(v, str) and len(v) > 2000 for v in value):
        return None
    try:
        key = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return None
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return key
    return key if len(key) <= 65536 else None


def bounds(items, sources):
    """Indexes bind claims to this assessment's versioned bibliography. No free-standing scores."""
    if not isinstance(items, list) or not 1 <= len(items) <= 16:
        raise ValueError("prior_bounds requires one to sixteen scoped, sourced bounds")
    for item in items:
        if (not isinstance(item, dict) or set(item) != {"source", "locator", "derivation", "metric", "assumptions"}
                or type(item["source"]) is not int or not 1 <= item["source"] <= len(sources)
                or not metric(item["metric"]) or "integer_bound" in item["metric"]
                or premise_key(item["assumptions"]) is None
                or not all(isinstance(t, str) and t.strip() and len(t) <= 2000
                           for t in (item["locator"], item["derivation"]))):
            raise ValueError("Each prior bound needs a source index, locator, derivation, exact metric and assumptions.")
    return items


def same_scope(candidate, settings, prior):
    return (all(candidate[k] == prior["metric"][k] for k in ("name", "scope", "direction"))
            and settings == premise_key(prior["assumptions"]))


def compare(check, priors, *, post_run=False):
    """Conservative same-scope dominance test. It can withhold credit, never establish priority."""
    result = {"phase": "post_run" if post_run else "investigation", "priority": "unestablished"}
    candidate = check.get("progress_metric")
    if (check.get("status") not in {"verified", "partial", "conditional"}
            or check.get("needs_recheck") or check.get("later_researcher_context")
            or not isinstance(check.get("verified_claim"), str) or not check["verified_claim"].strip()
            or not check.get("evidence_sha256")):
        return dict(result, relation="unchecked")
    conditions = check.get("assumptions", [])
    scope = premise_key(conditions)
    if scope is None or (check["status"] == "conditional" and not conditions):
        return dict(result, relation="uncertain_premises")
    if not metric(candidate):
        return dict(result, relation="no_numeric_metric")
    comparable = [prior for prior in priors if same_scope(candidate, scope, prior)]
    if not comparable:
        return dict(result, relation="no_matching_baseline")
    # A refreshed copy of an equally strong source can clear a stale reading.
    # Never select a numerically weaker reference just because it is newer.
    sign = 1 if candidate["direction"] == "min" else -1
    kind = candidate.get("integer_bound")

    def rank(item):
        raw = item["metric"]["value"]
        return sign * strength(raw, kind), item.get("stale_at_assessment", False), sign * exact(raw)

    best = min(comparable, key=rank)
    a, b = exact(candidate["value"]), exact(best["metric"]["value"])
    gain = sign * (b - a)
    if kind:
        # Only the registered checker can declare discreteness. Preserve both raw values.
        current = strength(candidate["value"], kind)
        prior = strength(best["metric"]["value"], kind)
        result["integer_bound"] = dict(kind=kind, candidate=current, baseline=prior, raw_signed_gain=str(gain))
        gain = sign * (prior - current)
    return dict(result, relation="candidate_improvement" if gain > 0 else "prior_implies_candidate",
                baseline=dict(best), signed_gain=str(gain))


def passage(report, citation):
    # Source numbers are local to one assessment. A new reading of the same
    # edition must retain the scope recorded at the cited passage.
    source = report["sources"][citation["source"] - 1]
    return source["url"], source["version"], citation["locator"]


def applies(check, report, passages):
    """A repeated sentence can describe two incompatible experiments."""
    comparison = report.get("comparison")
    if not comparison:
        return True
    settings = check.get("assumptions", [])
    if check.get("status") == "conditional" and not settings:
        return False
    expected = premise_key(settings)
    if expected is None or expected != premise_key(comparison.get("assumptions", [])):
        return False
    # The same passage can describe multiple experiments. Keep their numeric
    # bounds but withhold an ambiguous interpretation of the passage.
    linked = passages.get(passage(report, comparison), ())
    candidate = check.get("progress_metric")
    return not linked or (metric(candidate) and all(same_scope(candidate, expected, p) for p in linked))


def assessments(state):
    """Read the applicable source assessments once for a complete trace."""
    from integrations import user_context
    priors, reviews, passages = [], {}, {}
    for index, entry in enumerate(state["history"], 1):
        record = entry.get("research", {}).get("assessment")
        if not record:
            continue
        # Withdrawing a bound cannot broaden another reading of this passage.
        # Its scope can restrict, never supply a numerical result.
        for item in record.get("prior_bounds", []):
            passages.setdefault(passage(record, item), []).append(item)
        if user_context.affects(state, index):
            continue
        if record.get("phase") == "novelty" and isinstance(record.get("candidate"), str):
            reviews.setdefault(record["candidate"], []).append(dict(record, attempt=index))
        for item in record.get("prior_bounds", []):
            source = record["sources"][item["source"] - 1]
            priors.append(dict(item, source_index=item["source"], source=source["url"], version=source["version"],
                               accessed_on=source["accessed_on"], assessment_attempt=index,
                               stale_at_assessment=source["url"] in record.get("stale_sources", [])))
    if reviews:
        import research_policy
        pending = research_policy.current(state)[2]
    else:
        pending = None
    return priors, reviews, pending, passages


def for_finding(state, check, attempt, *, reports=None):
    """Keep every applicable report. Reassessment can retract a source or a finding."""
    from integrations import user_context

    priors, indexed, pending, passages = reports if reports is not None else assessments(state)
    claim = check.get("verified_claim")
    reviews = indexed.get(claim, []) if isinstance(claim, str) else []
    reviews = [r for r in reviews if applies(check, r, passages)]
    if not priors and not reviews:
        return None
    if user_context.affects(state, attempt):
        check = dict(check, later_researcher_context=True)
    result = compare(check, priors)
    result["basis"] = "reported sources, verify the derivations independently"
    if "baseline" in result:
        baseline = result["baseline"]
        result["review_after_attempt"] = baseline["assessment_attempt"] > attempt
        if result["review_after_attempt"]:
            result["phase"] = "later_review"
        if baseline["stale_at_assessment"] and result["relation"] == "candidate_improvement":
            result["relation"] = "refresh_required"
    if reviews:
        # A numeric gain over one reference cannot override a reported implication
        # from another reference, even if the most recent report omits the latter.
        review = next((r for r in reversed(reviews)
                       if r.get("comparison", {}).get("relation") == "implies_candidate"), reviews[-1])
        result["review_attempt"] = review["attempt"]
        result["review_pending"] = pending == review["candidate"]
        if "comparison" in review:
            comparison = review["comparison"]
            result["reported_relation"] = comparison["relation"]
            result["review_source_index"] = comparison["source"]
            if comparison["relation"] == "implies_candidate" and result["relation"] not in (
                    "prior_implies_candidate", "uncertain_premises", "unchecked"):
                result["relation"] = "reported_prior_implication"
                if review["attempt"] > attempt:
                    result.update(phase="later_review", review_after_attempt=True)
    if result.get("review_after_attempt") and "baseline" in result:
        # Keep a numerical comparison with then-available, still-undisputed sources
        # only if the original scientific result has not changed on recheck.
        original = state["history"][attempt-1].get("check", {})
        fields = ("status", "progress_metric", "assumptions", "verified_claim", "evidence_sha256",
                  "dependency_sha256", "verifier_scope")
        if check.get("status") == "conditional":
            fields += ("detail",)
        if all(json.dumps(original.get(k), sort_keys=True) == json.dumps(check.get(k), sort_keys=True)
               for k in fields):
            earlier = compare(original, (item for item in priors if item["assessment_attempt"] <= attempt))
            if "baseline" in earlier:
                source = earlier["baseline"]
                result["earlier_numeric_comparison"] = {
                    k: source[k] for k in ("assessment_attempt", "source_index", "metric", "stale_at_assessment")}
                result["earlier_numeric_comparison"]["signed_gain"] = earlier["signed_gain"]
                if "integer_bound" in earlier:
                    result["earlier_numeric_comparison"]["integer_bound"] = earlier["integer_bound"]
    return result


def summary(state, check, attempt):
    """Project the strongest witness's own source history without copying private URLs."""
    result = for_finding(state, check, attempt)
    if not result or not ("baseline" in result or "reported_relation" in result):
        return None
    fields = ("phase", "relation", "priority", "signed_gain", "integer_bound", "review_attempt",
              "review_source_index", "reported_relation", "review_pending")
    brief = {k: result[k] for k in fields if k in result}
    if "baseline" in result:
        baseline = result["baseline"]
        brief["baseline"] = dict(attempt=baseline["assessment_attempt"], source=baseline["source_index"],
                                 value=baseline["metric"]["value"], stale=baseline["stale_at_assessment"])
    if "earlier_numeric_comparison" in result:
        brief["earlier_signed_gain"] = result["earlier_numeric_comparison"]["signed_gain"]
    return brief


def assessment(value):
    """Validate a separate reading under the same rules as an in-run source report."""
    import research_policy
    from integrations.lineage import digest

    if not isinstance(value, dict):
        raise ValueError("Supply a source assessment object.")
    reply = {"research_check": value}
    if value.get("phase") == "novelty":
        reply["novelty_review"] = value.get("candidate")
    report = research_policy.record({"history": []}, reply)["assessment"]
    if not report.get("prior_bounds") and not report.get("comparison"):
        raise ValueError("Supply prior_bounds or an exact-candidate comparison in the assessment.")
    return dict(report, input_sha256=digest(value),
                basis="Reported sources only. Check their hypotheses and derivations.")


def post_run(trace, value, *others):
    """Compare all supplied readings without changing the run or giving priority credit."""
    by_digest = {}
    for source in (value, *others):
        report = assessment(source)
        by_digest[report["input_sha256"]] = report
    reports = [by_digest[k] for k in sorted(by_digest)]
    multiple = len(reports) > 1
    # Preserve the original wire format for a single distinct reading. In a
    # collection, source numbers are local to their one-based assessment.
    if multiple:
        trace["post_run_assessments"] = reports
    else:
        trace["post_run_assessment"] = reports[0]
    priors, reviews, passages = [], {}, {}
    for i, report in enumerate(reports, 1):
        for item in report.get("prior_bounds", []):
            passages.setdefault(passage(report, item), []).append(item)
            priors.append(dict(item, assessment=i) if multiple else item)
        if "comparison" in report:
            reviews.setdefault(report["candidate"], []).append((i, report))

    for row in trace["findings"]:
        if row["state"] != "current":
            continue
        outcome = compare(dict(row, verified_claim=row["statement"]), priors, post_run=True)
        # A weaker source cannot award discovery credit or cancel a reported implication.
        if outcome["relation"] == "candidate_improvement":
            outcome["relation"] = "weaker_reference"
        readings = reviews.get(row["statement"], []) if isinstance(row["statement"], str) else []
        matches = [dict(assessment=i, relation=r["comparison"]["relation"]) for i, r in readings
                   if applies(row, r, passages)]
        if matches:
            if multiple:
                outcome["comparisons"] = matches
            relations = {m["relation"] for m in matches}
            if "implies_candidate" in relations:
                outcome["reported_relation"] = "implies_candidate"
                if outcome["relation"] in ("no_matching_baseline", "no_numeric_metric", "weaker_reference"):
                    outcome["relation"] = "reported_prior_implication"
            elif len(relations) == 1:
                outcome["reported_relation"] = matches[0]["relation"]
        if "baseline" in outcome or matches:
            row["post_run"] = outcome
    return trace
