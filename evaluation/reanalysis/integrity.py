"""Extra checks on the released records, separate from scientific grading."""
from copy import deepcopy
from math import isfinite
import re

from scoring import FIELDS, require


def eligible_exits(events):
    """A finished in-budget command must account for a save, even on timeout."""
    from freeze import CPU
    previous, cpu, eligible = 0, 0, []
    for n, event in enumerate(events, 1):
        kind = event["kind"]
        t = event["elapsed"]
        require(isfinite(t) and t >= previous, "Invalid event clock")
        previous = t
        if kind == "launch":
            require(set(event) == {"kind", "elapsed", "category", "tool"}
                    and re.fullmatch(r"python[0-9.]*", event["tool"]) and event["category"] in
                    {"submit", "engine", "research", "public", "solver", "other"}, "Unexpected launch")
        elif kind == "exit":
            require(set(event) == {"kind", "elapsed", "code", "wall", "cpu", "forced"}
                    and type(event["forced"]) is bool and type(event["code"]) is int
                    and all(isfinite(event[k]) and event[k] >= 0 for k in ("wall", "cpu")), "Invalid exit")
            cpu += event["cpu"]
            if event["forced"] or cpu > CPU:
                require(n == len(events), "Work continued after termination")
            else:
                eligible.append(n)
        else:
            require(kind == "finish" and set(event) == {"kind", "elapsed"} and n == len(events),
                    "Invalid finishing event")
    return eligible


def validate_receipt(target, record, deadline):
    def tag(x):
        return type(x) is str and re.fullmatch(r"[a-f0-9]{64}", x)

    require(set(target) == set(FIELDS) and all(map(tag, target.values())), "Malformed target")
    events, frames, closed = record["events"], record["snapshots"], record["closed"]
    numeric = {"setup_cpu", "setup_wall", "instructions_bytes", "instructions_tokens", "solver_bytes"}
    flags = {"loop_log", "refreshed", "invalid"}
    require(record.keys() <= numeric | flags | {"id", "closed", "events", "snapshots", "late"},
            "Unexpected receipt field")
    for k in numeric & record.keys():
        v = record[k]
        require(v is None or (type(v) in (float, int) and isfinite(v) and v >= 0), "Invalid resource field")
    require(all(type(record[k]) is bool for k in flags & record.keys()), "Invalid flag")
    commitments, witnesses = {}, {}
    if record.get("invalid"):
        require(not frames and not events and closed is None, "Evidence on an invalid slot")
        return
    exits = eligible_exits(events)
    finishes = events and events[-1]["kind"] == "finish"
    if closed is not None:
        require(finishes and 0 <= closed <= deadline and events[-1]["elapsed"] <= closed, "Unconfirmed finish")
    prefixes = []
    for f in frames:
        base = {"events", "elapsed", "size", "commitment", "submitted"}
        require(set(f) in (base, base | {"attained", "profile"}), "Malformed frame")
        fields = f["submitted"]
        require(type(fields) is dict and fields.keys() <= set(FIELDS) and all(map(tag, fields.values())),
                "Unexpected field or malformed digest")
        require(tag(f["commitment"]) and type(f["size"]) is int and 0 <= f["size"] <= 65536,
                "Bad input commitment")
        require(f["size"] > 0 or not fields, "Answer fields on an empty file")
        if fields.get("witness") == target["witness"]:
            require(f.get("attained") == target["best"] and f.get("profile") == target["payoffs"],
                    "Canonical witness contradicts the independent check")
        if "attained" in f:
            require("witness" in fields and tag(f["attained"]) and tag(f["profile"]),
                    "Attainment without a witness")
        signature = (f["size"], fields)
        require(commitments.setdefault(f["commitment"], signature) == signature, "Inconsistent answer")
        if "witness" in fields:
            result = (f.get("attained"), f.get("profile"))
            require(witnesses.setdefault(fields["witness"], result) == result, "Inconsistent evaluation")
        n = f["events"]
        require(type(n) is int and 0 < n <= len(events) and events[n-1]["kind"] == "exit"
                and events[n-1]["elapsed"] <= f["elapsed"] <= deadline
                and (n == len(events) or f["elapsed"] <= events[n]["elapsed"]), "Unbound snapshot")
        if not prefixes and n == 2 and events[1]["code"] == 0:
            require(set(fields) == {"witness"}, "Credited opening answer")
        prefixes.append(n)
    require([s["elapsed"] for s in frames] == sorted(s["elapsed"] for s in frames),
            "Reversed answer observations")
    for excluded in record.get("late", []):
        n, t = excluded["events"], excluded["elapsed"]
        require(set(excluded) == {"events", "elapsed"} and type(n) is int and n in exits
                and isfinite(t) and t > deadline and events[n-1]["elapsed"] <= t
                and (n == len(events) or t <= events[n]["elapsed"]), "Invalid late snapshot")
        prefixes.append(n)
    expected = exits.copy()
    if finishes:
        require(exits and exits[-1] == len(events)-1, "No completed command")
        expected.append(exits[-1])
    # A failed refresh can exit before writing the starting design.
    require(prefixes == expected or (exits and events[exits[0]-1]["code"] != 0 and prefixes == expected[1:]),
            "Missing or duplicated snapshot, including closure")


def controls(target, record, deadline):
    """A closing frame must exist, with a witness if attainment was recorded."""
    for change in ("absent", "finish", "unmatched", "extra", "profile"):
        bad = deepcopy(record)
        last = bad["snapshots"][-1]
        if change == "absent":
            bad["snapshots"].pop()
        elif change == "finish":
            bad["events"].append(bad["events"][-1])
        elif change == "unmatched":
            del last["submitted"]["witness"]
        elif change == "extra":
            last["submitted"]["extra"] = target["best"]
        else:
            del last["profile"]
        try:
            validate_receipt(target, bad, deadline)
        except ValueError:
            continue
        raise ValueError("Missed malformed record: " + change)


def validate_series(lock, records):
    deadline = lock["limits"]["wall"]
    tested = False
    for slot, record in zip(lock["allocation"], records, strict=True):
        require(record["id"] == slot["id"], "Unexpected slot")
        target = lock["cases"][slot["case"]]["expected"]
        validate_receipt(target, record, deadline)
        if not tested and record["closed"] is not None and "attained" in record["snapshots"][-1]:
            controls(target, record, deadline)
            tested = True
