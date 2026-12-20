"""Historical evidence audit. Run in a separate interpreter from the new assessment."""
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
OLDER = HERE.parent/"frontiers/limits"
sys.path.insert(0, str(OLDER))
from evidence import OUT, windows, require

LABEL = re.compile(rb"(?i)\b(?:x[- ]?factor|z[- ]?factor|autoresearch|mathrsi|native (?:arm|agent|workflow))\b|/desks/|\.agents/skills/")
PRIVATE = re.compile(r"(^|/)(review|grading|solution|answers|other_desks|results)(/|\.|$)")


def audit():
    # First reconstruct both independent grade sheets and the original cost table
    # against the signed-off inventories, labels and observed command prefixes.
    rows = list(windows())
    participants = [json.loads(line) for line in gzip.decompress((OUT/"windows.jsonl.gz").read_bytes()).splitlines()]
    inventories = json.loads(gzip.decompress((OUT/"materials.json.gz").read_bytes()))
    require(len(rows) == 2*len(participants) == 64, "Original trial count")
    hints, seen, repeated = [], defaultdict(set), []
    roles = ("native", "current", "frozen", "short", "auto", "mathrsi")
    result = {}
    for r in rows:
        path = OUT/r["task"]/r["label"]
        for file in path.rglob("*"):
            if file.is_file() and file.stat().st_size and LABEL.search(file.read_bytes()):
                hints.append([r["task"], r["label"], str(file.relative_to(path))])
        if r["report"]:
            text = (path/"report.md").read_bytes().strip()
            seen[hashlib.sha256(text).hexdigest()].add(r["id"])
    for ids in seen.values():
        if len(ids) > 1:
            repeated.append(sorted(ids))
    final = rows[1::2]
    for a, b, window in zip(rows[::2], final, participants, strict=True):
        require(a["id"] == b["id"] == window["plan"]["id"], "Pair mismatch")
        for r in (a, b):
            qualifies = (r["report"] and not window["invalid"] and
                         all(rev["verified"] and rev["level"] >= 2 and not rev["central_error"]
                             for rev in r["readings"]))
            require(qualifies == r["joint"], "Independent score disagrees")
            if r["observed"] is not None:
                require(r["observed"] <= r["cutoff"], "Late observation credited")
    for arm in roles:
        end = [r for r in final if r["arm"] == arm]
        result[arm] = dict(n=len(end), joint=sum(r["joint"] for r in end),
                           early=sum(r["joint"] for r in rows[::2] if r["arm"] == arm),
                           confirmed=sum(r["joint"] and r["stop"] == "participant" for r in end),
                           registered=sum(r["registered"] for r in end),
                           stop=dict(Counter(r["stop"] for r in end)),
                           wall=round(sum(r["charged_time"] for r in end), 2),
                           cpu=round(sum(r["charged_cpu"] for r in end), 2),
                           failed=sum(r["failures"] for r in end))
    return dict(windows=len(participants), observations=len(rows), arms=result,
                workflow_names=hints, identical_reports_across_windows=repeated,
                unexpected_paths=sorted({p for files in inventories.values() for p in files if PRIVATE.search(p)}),
                disputed=sum(bool(r["invalid"]) for r in participants),
                interrupted=sum(r["usage"]["censored"] for r in participants),
                disagreement=sum(r["first"] != r["second"] for r in rows))


if __name__ == "__main__":
    result = audit()
    cached = HERE/"archive.json"
    if cached.exists():
        require(json.loads(cached.read_bytes()) == result, "Historical audit changed")
    print(json.dumps(result, sort_keys=True, indent=2))
