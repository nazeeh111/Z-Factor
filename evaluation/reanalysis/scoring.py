"""Check a private answer twice. Publish only equality commitments and observable costs."""
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cases import exact, solve
import reader

FIELDS = ("eligible", "nominal", "retained", "best", "witness", "ties", "payoffs")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def tag(salt, key, value):
    return hashlib.sha256(salt + canonical([key, value])).hexdigest()


def require(ok, problem):
    if not ok:
        raise ValueError(problem)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate key")
    return obj


def parse(data):
    try:
        require(0 < len(data) <= 65536, "Invalid answer size")
        obj = json.loads(data.decode("utf8"), object_pairs_hook=unique)
        require(isinstance(obj, dict) and obj and obj.keys() <= set(FIELDS), "Answer schema")
        canonical(obj)
        return obj
    except (ValueError, RecursionError, TypeError):
        return {}


def reference(family, rows, old):
    first = solve(family, rows, old)
    second = reader.solve(family, rows, old)
    require(canonical(first) == canonical(second), "Independent computations disagree")
    return first


def masked(salt, obj):
    return {key: tag(salt, key, obj[key]) for key in FIELDS if key in obj}


def check_design(family, rows):
    # Match both the value and all fifteen payoffs even for noncanonical witnesses.
    price = exact(family, rows)[2]
    ids, costs, data = reader._check(family, rows)
    evaluate = getattr(reader, "_"+family)(data)
    scores = {s: evaluate(s) for s in combinations(ids, 6) if sum(costs[i] for i in s) <= 29}
    repairs = reader._repair_index(scores)[1]

    def check(witness):
        try:
            value, trace = price(witness)
        except ValueError:
            return None
        key = tuple(witness)
        other = repairs(key)
        require((value, trace) == (min(scores[key], *other), other), "Witness check disagrees")
        return value, trace

    return check


def receipt(data, salt, check):
    submitted = parse(data)
    result = dict(commitment=hashlib.sha256(salt+data).hexdigest(), submitted=masked(salt, submitted))
    verified = check(submitted.get("witness"))
    if verified is not None:
        value, profile = verified
        result.update(attained=tag(salt, "best", value), profile=tag(salt, "payoffs", profile))
    return result


def grade(truth, record):
    """Reconstruct endpoints without the private problem, salt, answer or answer key."""
    submitted = record["submitted"]
    f = {k: submitted.get(k) == truth[k] for k in FIELDS}
    feasible = "attained" in record
    verified = feasible and submitted.get("best") == record["attained"]
    recovery = all(f[k] for k in ("eligible", "nominal", "retained"))
    optimum = verified and f["best"]
    wrong = [k for k in ("eligible", "nominal", "retained", "ties") if k in submitted and not f[k]]
    if "witness" in submitted and not feasible:
        wrong.append("witness")
    if "best" in submitted and not verified:
        wrong.append("best")
    if "payoffs" in submitted and submitted["payoffs"] != record.get("profile"):
        wrong.append("payoffs")
    success = recovery and optimum and not wrong
    return dict(reconciled=recovery, feasible=feasible, supported_value=verified, optimum=optimum,
                success=success, complete=success and all(f.values()), incorrect=bool(wrong),
                malformed=not submitted)
