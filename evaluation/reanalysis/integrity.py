"""Extra checks on the released records, separate from scientific grading."""
from copy import deepcopy
import re

from scoring import FIELDS, require


def validate_receipt(target, record, deadline):
    def tag(x):
        return type(x) is str and re.fullmatch(r"[a-f0-9]{64}", x)

    require(set(target) == set(FIELDS) and all(map(tag, target.values())), "Malformed target")
    events, frames, closed = record["events"], record["snapshots"], record["closed"]
    if record.get("invalid"):
        require(not frames and not events and closed is None, "Evidence on an invalid slot")
        return
    finishes = [i for i, e in enumerate(events) if e["kind"] == "finish"]
    require(not finishes or finishes == [len(events)-1], "Nonterminal or repeated finish")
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
        if "attained" in f:
            require("witness" in fields and tag(f["attained"]) and tag(f["profile"]),
                    "Attainment without a witness")
        n = f["events"]
        require(type(n) is int and 0 < n <= len(events) and events[n-1]["kind"] == "exit"
                and events[n-1]["elapsed"] <= f["elapsed"] <= deadline
                and (n == len(events) or f["elapsed"] <= events[n]["elapsed"]), "Unbound snapshot")
        prefixes.append(n)
    require(prefixes == sorted(prefixes), "Reversed snapshots")
    if closed is not None:
        exits = [i+1 for i, e in enumerate(events) if e["kind"] == "exit"]
        require(exits and exits[-1] == len(events)-1, "No completed command")
        expected = exits + [exits[-1]]
        # The opening command alone can fail before it writes a starting file.
        require(prefixes == expected or (events[exits[0]-1]["code"] != 0 and prefixes == expected[1:]),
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
