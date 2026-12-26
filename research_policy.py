"""Protocol for recording bounded research checks and changes of approach."""
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

COVERAGE = ("literature", "status", "overlap")
SOURCE_FIELDS = ("url", "title", "version", "observation")
TRIGGERS = {
    "moonshot": {"structural_bottleneck", "frontier_scale"},
    "focused": {"falsifiable_subclaim", "probe_refuted"},
}


def bounded_text(value, limit=2000):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def is_source_url(url):
    try:
        parsed = urlsplit(url)
        return (parsed.scheme in ("http", "https") and parsed.hostname is not None
                and not any(char.isspace() for char in url))
    except ValueError:
        return False


def assessment(value):
    if isinstance(value, dict) and value.keys() == {"local_calculation"}:
        reason = value["local_calculation"]
        if not bounded_text(reason):
            raise ValueError("Explain why the calculation uses only the supplied inputs.")
        value = {"phase": "intake", "scope": reason, "sources": [],
                 "coverage": {area: {"status": "not_applicable", "detail": reason} for area in COVERAGE}}
    if not isinstance(value, dict) or value.get("phase") not in ("intake", "novelty"):
        raise ValueError("research_check requires an intake or novelty phase")
    if not bounded_text(value.get("scope")):
        raise ValueError("research_check requires a bounded search scope")
    if value["phase"] == "novelty" and not bounded_text(value.get("candidate")):
        raise ValueError("novelty assessment requires exact candidate text")
    sources = value.get("sources")
    if not isinstance(sources, list) or len(sources) > 8:
        raise ValueError("research_check requires up to eight source records")
    for source in sources:
        if not isinstance(source, dict) or not all(
            bounded_text(source.get(key)) for key in SOURCE_FIELDS
        ):
            raise ValueError("source requires URL, title, date or version, and observation")
        if not is_source_url(source["url"]):
            raise ValueError("source URL must be an absolute HTTP or HTTPS URL")
        try:
            accessed = source["accessed_on"]
            if not isinstance(accessed, str) or date.fromisoformat(accessed).isoformat() != accessed:
                raise ValueError("use YYYY-MM-DD")
        except (KeyError, ValueError):
            raise ValueError("source accessed_on must be YYYY-MM-DD") from None
    coverage = value.get("coverage")
    if not isinstance(coverage, dict) or set(coverage) != set(COVERAGE):
        raise ValueError("research_check requires literature, status, and overlap coverage")
    for item in coverage.values():
        if not isinstance(item, dict) or item.get("status") not in (
            "checked", "limited", "unavailable", "not_applicable"
        ) or not bounded_text(item.get("detail")):
            raise ValueError("each research coverage area requires status and detail")
    if not sources and any(item["status"] == "checked" for item in coverage.values()):
        raise ValueError("checked research coverage requires dated source evidence")
    result = {
        "phase": value["phase"],
        "scope": value["scope"],
        "coverage": {area: {key: coverage[area][key] for key in ("status", "detail")}
                     for area in COVERAGE},
        "sources": [{key: source[key] for key in (*SOURCE_FIELDS, "accessed_on")}
                    for source in sources],
    }
    if "prior_bounds" in value:
        from integrations.attribution import bounds
        result["prior_bounds"] = bounds(value["prior_bounds"], sources)
    if value["phase"] == "novelty":
        result["candidate"] = value["candidate"]
        if "comparison" in value:
            match = value["comparison"]
            if not isinstance(match, dict) or type(match.get("source")) is not int or not 1 <= match["source"] <= len(sources):
                raise ValueError("comparison.source must select a dated source by its one-based position")
            if match.get("relation") not in ("implies_candidate", "weaker", "incomparable", "uncertain"):
                raise ValueError("comparison requires the relation of the published result to the candidate")
            if not all(bounded_text(match.get(key)) for key in ("locator", "published_result", "reasoning")):
                raise ValueError("comparison requires a source locator, published result and reasoning about scope")
            result["comparison"] = {key: match[key] for key in ("source", "locator", "published_result", "relation", "reasoning")}
            if "assumptions" in match:
                from integrations.attribution import premise_key
                if premise_key(match["assumptions"]) is None:
                    raise ValueError("comparison.assumptions must identify the exact conditions")
                result["comparison"]["assumptions"] = match["assumptions"]
    return result


def objective_source(value, requested_url, sources):
    if not isinstance(value, dict) or value.get("requested_url") != requested_url:
        raise ValueError("intake objective_source must give the exact requested_url from the packet")
    status = value.get("status")
    detail = value.get("detail")
    result = dict(requested_url=requested_url, status=status)
    if status == "opened":
        url = value.get("url")
        if not any(source["url"] == url for source in sources):
            raise ValueError("opened objective_source url must identify a dated intake source")
        if url != requested_url and not bounded_text(detail):
            raise ValueError("a changed objective_source url requires the observed redirect in detail")
        result["url"] = url
    elif status == "unavailable":
        if not bounded_text(detail):
            raise ValueError("unavailable objective_source requires the attempted route and limitation in detail")
    else:
        raise ValueError("objective_source status must be opened or unavailable")
    if bounded_text(detail):
        result["detail"] = detail
    return result


def current(state):
    from integrations import user_context
    pathway = {"mode": "focused"}
    intake = None
    novelty = {}
    pending_novelty = None
    for index, entry in enumerate(state["history"], 1):
        recorded = entry.get("research", {})
        if "pathway" in recorded:
            pathway = dict(recorded["pathway"], attempt=index)
        if "novelty_review" in recorded:
            pending_novelty = recorded["novelty_review"]
        if "assessment" in recorded:
            check = dict(recorded["assessment"], attempt=index)
            if user_context.affects(state, index):
                # Withdraw the disputed comparison, retaining bibliographic history
                # so a correction alone never forces another paid intake round.
                check["later_researcher_context"] = True
                check.pop("prior_bounds", None)
                check.pop("comparison", None)
                if check["phase"] == "novelty":
                    continue
            if check["phase"] == "intake":
                intake = check
            else:
                novelty[check["candidate"]] = check
                if check["candidate"] == pending_novelty:
                    pending_novelty = None
    requests = state.get("moonshot_requests", ())
    if requests:
        after = requests[-1]
        if (pathway.get("attempt", 0) <= after <= len(state["history"])
                and (after < len(state["history"]) or state["status"] == "active")):
            pathway = {"mode": "moonshot", "origin": "operator", "after_attempt": after}
    return pathway, intake, pending_novelty, novelty


def intake_expired(intake):
    earliest = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    return bool(intake and intake.get("recorded_on", "") < earliest)


def pending_expired(packet):
    contract = packet.get("research_check", {})
    return (contract.get("enforced_intake") and contract.get("required") != "intake"
            and intake_expired(contract.get("latest_intake")))


def required(state, intake, pending):
    if intake_expired(intake) or (intake is None and (state["history"] or not state["config"].get("established"))):
        return "intake"
    return "novelty" if pending is not None else None


FOLLOW_UP = {
    "focused": "Spend the remaining rounds on the original question. Pursue a subproblem only if it helps answer that question.",
    "related": "If the main route is blocked, use a remaining round to test a promising related finding. Record its own claim and evidence, and identify the original gap.",
    "dynamic": "Compare another direct attempt with the most informative related test. Follow the evidence within the remaining rounds and record what the result establishes for the original question.",
}


def describe_pathway(state, packet, pathway):
    packet["pathway"] = pathway
    if pathway.get("attempt") == len(state["history"]) and not packet.get("recheck_candidate"):
        packet["guidance"] = "Test the recorded prediction: " + pathway["next_test"]
    if pathway["mode"] == "moonshot" and "reframe" not in packet:
        packet["instructions"] += (
            " Try a different representation or mechanism. Test its weakest assumption before scaling up."
        )
    if state["history"] or pathway["mode"] == "moonshot" or any(k in state["config"] for k in ("model", "prompt_model")):
        packet["instructions"] += (
            " Optional pathway_change takes to, trigger, rationale, next_test, evidence (attempts or assessed URLs)."
            " Use structural_bottleneck or frontier_scale for moonshot, falsifiable_subclaim or probe_refuted for focused."
        )


def describe(state, packet):
    pathway, intake, pending, novelty = current(state)
    phase = required(state, intake, pending)
    describe_pathway(state, packet, pathway)
    packet["research_check"] = {
        "required": phase,
        "enforced_intake": state["config"].get("live_research") is True,
        "latest_intake": intake,
        "novelty_candidate": pending,
        "latest_novelty": max(novelty.values(), key=lambda item: item["attempt"], default=None),
    }
    if phase in {"intake", "novelty"}:
        packet["instructions"] += (
            f" research_check needs phase {phase}, scope, sources (url, title, version, accessed_on YYYY-MM-DD,"
            " observation) and coverage. Give literature, status and overlap each a status (checked, limited,"
            " unavailable or not_applicable) and detail. Check what prior results already imply."
        )
    if phase == "intake" and state["config"].get("verifier"):
        packet["instructions"] += (
            " Optional prior_bounds entries take source (1-based), locator, derivation, assumptions (list)"
            " and metric (name, scope, direction, value)."
        )
    if phase == "novelty":
        packet["instructions"] += (
            " Match research_check.candidate to the pending text. Test equivalent formulations and stronger"
            " published results. Identify the specialization or the missing hypothesis. For a construction,"
            " check whether a relabeling or symmetry gives a known witness. When you find a comparable result,"
            " include comparison with source (1-based index in sources), locator (table, theorem or page),"
            " published_result, relation (implies_candidate, weaker, incomparable or uncertain) and reasoning"
            " about the assumptions and direction. For qualified claims copy the checker's exact"
            " assumptions into comparison.assumptions. Credit known consequences."
        )
    else:
        packet["instructions"] += " Request novelty_review with the exact claim before claiming novelty."
    locator = packet["objective"].strip()
    if is_source_url(locator):
        packet["research_check"]["objective_url"] = locator
        if phase == "intake":
            packet["instructions"] += (
                " Open objective_url. Include research_check.objective_source with requested_url copied in full."
                " For status opened, give the dated source's url and describe its claim and limits in its observation."
                " Document any redirect and its effect on scope or version in detail. For status unavailable,"
                " give the attempted route and remaining uncertainty in detail."
            )
    if phase == "intake" and not is_source_url(locator):
        packet["instructions"] += ' For supplied inputs alone, research_check may be {"local_calculation":"reason"}.'
    if phase == "intake" and packet["research_check"]["enforced_intake"]:
        packet["instructions"] += " Tools may precede intake."
        if state["config"].get("verifier"):
            packet["instructions"] += (
                " Combine intake and certificate unless review is pending."
            )


def record(state, response, objective_url=None):
    """Check protocol shape and references without endorsing model assertions."""
    pathway, intake, pending, novelty = current(state)
    result = {}
    check = response.get("research_check")
    request = response.get("novelty_review")
    if request is not None:
        if not bounded_text(request):
            raise ValueError("novelty_review must identify the exact candidate in bounded text")
        if pending is not None and request != pending:
            raise ValueError("finish the existing novelty assessment before requesting another")
        result["novelty_review"] = request
    if check is not None:
        check = assessment(check)
        if check["phase"] == "intake" and objective_url is not None:
            check["objective_source"] = objective_source(
                response["research_check"].get("objective_source"), objective_url, check["sources"]
            )
        if check["phase"] == "novelty" and check["candidate"] not in (pending, request):
            raise ValueError("novelty assessment must match the exact requested candidate")
        today = datetime.now(timezone.utc).date()
        if any(date.fromisoformat(source["accessed_on"]) > today for source in check["sources"]):
            raise ValueError("source access date is in the future")
        earliest = (today - timedelta(days=1)).isoformat()
        stale = [source["url"] for source in check["sources"] if source["accessed_on"] < earliest]
        if stale:
            check["stale_sources"] = stale
            if len(stale) == len(check["sources"]):
                for area in check["coverage"].values():
                    if area["status"] == "checked":
                        area["status"] = "limited"
                        area["detail"] = "All source access dates predate the live check. " + area["detail"]
        result["assessment"] = dict(check, recorded_on=today.isoformat())
    change = response.get("pathway_change")
    if change is not None:
        if not isinstance(change, dict) or change.get("to") not in ("focused", "moonshot"):
            raise ValueError("pathway_change requires focused or moonshot")
        target = change["to"]
        revision = target == pathway["mode"]
        if change.get("trigger") not in TRIGGERS[target] or (change["trigger"] == "probe_refuted" and pathway["mode"] != "moonshot"):
            raise ValueError("Choose a trigger that explains this change of approach.")
        if revision and ("attempt" not in pathway and "origin" not in pathway):
            raise ValueError("A revision needs an existing pathway decision.")
        if not all(bounded_text(change.get(key)) for key in ("rationale", "next_test")):
            raise ValueError("pathway_change requires a rationale and concrete next_test")
        if revision and change["next_test"].strip() == pathway.get("next_test", "").strip():
            raise ValueError("A pathway revision needs a different next test.")
        evidence = change.get("evidence")
        urls = {source["url"] for item in (intake, check, *novelty.values()) if item
                for source in item["sources"]}
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= 8 or not all(
            (type(ref) is int and 1 <= ref <= len(state["history"]))
            or (isinstance(ref, str) and ref in urls) for ref in evidence
        ):
            raise ValueError("pathway_change requires references to recorded attempts or assessed sources")
        last_switch = pathway.get("attempt", pathway.get("after_attempt", 0))
        fresh_urls = {source["url"] for item in (intake, *novelty.values()) if item and item["attempt"] > last_switch
                      for source in item["sources"] if source["url"] not in item.get("stale_sources", ())}
        if check:
            fresh_urls.update(source["url"] for source in check["sources"] if source["url"] not in check.get("stale_sources", ()))
        first_allowed = last_switch + (revision or change["trigger"] == "probe_refuted")
        if not any(
            (type(ref) is int and ref >= first_allowed) or (isinstance(ref, str) and ref in fresh_urls)
            for ref in evidence
        ):
            raise ValueError("pathway_change requires evidence from the current or subsequent checkpoint")
        result["pathway"] = {
            "mode": target, "previous": pathway["mode"], "trigger": change["trigger"],
            "rationale": change["rationale"], "next_test": change["next_test"], "evidence": evidence,
        }
    return result


def submission(state, packet, response, origin="model"):
    contract = packet.get("research_check")
    if origin == "established record":
        return {}, None
    if contract is None:
        if "pathway" in packet and "pathway_change" in response:
            return record(state, {"pathway_change": response["pathway_change"]}), None
        return {}, None
    research = record(state, response, contract.get("objective_url"))
    check = research.get("assessment", {})
    if "tool_call" in response:
        return research, None
    if contract.get("enforced_intake") and contract.get("required") == "intake":
        if check.get("phase") != "intake":
            raise ValueError("submit the required intake research_check before exploration")
        if ((state["config"].get("verifier") or origin == "recorded result")
                and response.get("certificate") is not None
                and not research.get("novelty_review")
                and not contract.get("novelty_candidate")):
            return research, None
        return research, "Intake assessment recorded. Submit a candidate in a subsequent round."
    if check.get("phase") == "novelty" and response.get("certificate") is None:
        return research, "Source assessment recorded separately from the scientific submission."
    if check.get("phase") != "novelty" and ("novelty_review" in research or contract.get("required") == "novelty"):
        return research, "Novelty review awaits a scoped assessment of the exact candidate."
    return research, None
