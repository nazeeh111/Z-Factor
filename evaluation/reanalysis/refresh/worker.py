"""One exact calculation, called directly and as the registered verifier."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reader import solve

NAMES = [f"{i}.json" for i in range(6)]
CODE = ("worker.py", "reader.py")


def calculate(data):
    case = json.loads(data)
    return solve(case["family"], case["rows"], case["previous"])[0]


def claim():
    request = json.load(sys.stdin)
    index = request["response"]["certificate"]["evidence_group"]
    value = calculate(Path(NAMES[int(index)]).read_bytes())
    return dict(status="partial", verified_claim=json.dumps(value, sort_keys=True),
                detail="Evaluated one finite design using exact integer objectives.")


def snapshot(paths):
    return {f: sha256(Path(f).read_bytes()).hexdigest() for f in paths}


def direct(reuse):
    before = snapshot(CODE+tuple(NAMES))
    previous = json.loads(Path("previous.json").read_bytes()) if reuse else {}
    old = previous.get("hashes", {})
    same = all(old.get(f) == before[f] for f in CODE)
    output = []
    changed = []
    for i, name in enumerate(NAMES):
        if same and old.get(name) == before[name]:
            output.append(previous["answers"][i])
        else:
            output.append(calculate(Path(name).read_bytes()))
            changed.append(i)
    if snapshot(before) != before:
        raise ValueError("Input changed during calculation")
    return dict(answers=output, hashes=before, checked=changed)


def ledger(mode):
    import contextlib
    import io
    sys.path.insert(0, str(Path("engine").resolve()))
    import xfactor
    path = Path("run").resolve()
    if mode == "register":
        groups = {str(i): [name] for i, name in enumerate(NAMES)}
        cfg = dict(verifier=["python3", "-IBS", "worker.py", "claim"], evidence_files=CODE,
                   evidence_groups=groups, memory=False, timeout=900)
        Path("settings.json").write_text(json.dumps(cfg))
        with contextlib.redirect_stdout(io.StringIO()):
            xfactor.main(["start", "--run", "run", "--config", "settings.json", "--steps", "6",
                          "--involvement", "autonomous", "Verify all six designs."])
        state = xfactor.restore_state(json.loads((path/"state.json").read_bytes()))
        for i in groups:
            packet = xfactor.prompt(path, state)
            xfactor.submit(path, state, dict(request_id=packet["request_id"], strategy="Exact optimization.",
                           claim=f"Evaluate case {i}.", certificate=dict(evidence_group=i)))
        trace = xfactor.lineage.trace(state)
    else:
        state = xfactor.restore_state(json.loads((path/"state.json").read_bytes()))
        trace = xfactor.lineage.retest(path, state, fresh=(mode == "all"))
    trace = xfactor.lineage.claims(trace)
    if trace["counts"] != {"current": 6}:
        raise ValueError("Missing result")
    return dict(answers=[json.loads(r["statement"]) for r in trace["findings"]],
                checked=[i-1 for i in trace["rechecked"]])


if __name__ == "__main__":
    operation = sys.argv[1]
    if operation == "claim":
        result = claim()
    elif operation in {"direct", "cache"}:
        result = direct(operation == "cache")
    elif operation in {"register", "select", "all"}:
        result = ledger(operation)
    else:
        sys.exit("Choose a known method")
    print(json.dumps(result, sort_keys=True))
