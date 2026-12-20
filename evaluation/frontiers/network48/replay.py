"""Replay both checked constraints, then change each argument in a temporary copy."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parents[2]/"xfactor.py"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def replay(work):
    def call(action, *options, response=None):
        result = subprocess.run([sys.executable, "-BS", ENGINE, action,
                                 *(["--run"] if action=="start" else []), "run", *options],
                                input=json.dumps(response) if response else "", cwd=work,
                                stdout=subprocess.PIPE, text=True, check=True)
        return json.loads(result.stdout)

    call("start", "--native", "--config", "project.json", "--steps", "6", "--goal-file", "objective.txt")
    submissions = json.loads((work/"responses.json").read_bytes())
    for index, answer in enumerate(submissions):
        packet = call("next")
        need(packet["remaining"] == 6-index and packet == call("next"), "Resume changed the request")
        call("submit", "-", response=dict(answer, request_id=packet["request_id"]))
    ledger = work/"run/state.json"
    history = json.loads(ledger.read_bytes())["history"]
    trace = call("trace", "--claims")
    a, b = trace["findings"]
    need(trace["counts"] == {"current": 2} and a["depends_on"] == [] and b["depends_on"] == [1]
         and a["status"] == b["status"] == "conditional" and len(a["assumptions"]) == 2
         and b["assumptions"][:-1] == a["assumptions"]
         and [a["statement"], b["statement"]] == [row["claim"] for row in submissions],
         "Wrong scope or verdict")
    premise = dict(status=a["status"], verified_claim=a["statement"], assumptions=a["assumptions"],
                   detail="The reductions have been withdrawn.")
    changed = dict(objective=trace["objective"], response=submissions[1], premises={"1": premise})
    result = subprocess.run([sys.executable, "-IBS", "check.py"], input=json.dumps(changed),
                            cwd=work, capture_output=True, text=True, check=True)
    need(json.loads(result.stdout) == {"status": "unresolved", "detail": "Missing or changed square exclusion."},
         "An altered qualification still supported the second inference")
    print(a["statement"], b["statement"], "Both require the reviewed reductions.", flush=True)
    def scientific(page):
        # The original and a later reading have different receipt numbers.
        return [{k:v for k,v in row.items() if k != "recheck"} for row in page["findings"]]

    for name, number, states in [("pent.md", 2, ["current","stale"]),
                                 ("square.md", 1, ["stale","blocked"])]:
        file = work/name
        original = file.read_bytes()
        file.write_bytes(original.replace(b"48", b"47", 1))
        changed = call("trace")
        need([r["state"] for r in changed["findings"]] == states, "Missed a changed proof")
        held = call("retest", "--claims")
        need(held["rechecked"] == [number] and held["counts"].get("unresolved") == 1
             and held["counts"].get("blocked", 0) == int(number == 1), "Incorrect withdrawal")
        file.write_bytes(original)
        restored = call("retest", "--claims")
        need(scientific(restored) == scientific(trace) and restored["remaining"] == 4,
             "Restoring the source did not recover the original result")
        print(name, states, "withdrawn", held["rechecked"], "restored", restored["rechecked"])
    fresh = call("retest", "--all", "--claims")
    need(fresh["rechecked"] == [1, 2] and scientific(fresh) == scientific(trace)
         and json.loads(ledger.read_bytes())["history"] == history, "Full audit disagrees")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()/"network"
        shutil.copytree(HERE, work, ignore=shutil.ignore_patterns("__pycache__"))
        replay(work)
