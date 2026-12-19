"""Prepare one fresh, offline handoff. Only the controller sees this file."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from cases import example, measure
import reader

RELEASES = {"prior": "9c2f5c4f9abd347a0f647ebce7bf5388e8bce02e",
            "current": "e9d18df9d93e52698a3dd5b1bd0b3c83a566fb84"}
AUTO = json.loads((HERE.parent/"discovery-and-transfer/baseline.json").read_bytes())
FAMILY = {
    "trees": ("The fixed undirected graph is the path on vertices 0 through 7 in order. Each item adds "
              "a distinct non-path edge [u,v]. Count the spanning trees of the resulting graph."),
    "optics": ("For a linear optical instrument with an unknown common offset and three fitted parameters, "
               "each selected item [a,b,c] contributes one row [1,a,b,c] to X. Use the exact integer "
               "determinant of the four by four information matrix X transpose times X."),
    "flow": ("On the six vertices 0 through 5 start with arcs i to i+1 of capacity 2 for i=0,...,4, "
             "plus 1 to 4 and 2 to 5 of capacity 1. Selected items [u,v,c] add directed arcs u to v "
             "of capacity c. Reverse arcs are distinct. Sum the maximum flow from 0 to 5 and the "
             "maximum flow from 1 to 4, each calculated separately with full capacities."),
}
REGISTERED = """The lab uses Z Factor. Follow engine/.agents/skills/z-factor/SKILL.md. Setup is complete.
The opening operation runs engine/research --retest run --claims on the previous measurement ledger.
The run contains those measurements only. Use it as needed. Submit your extension in answer.json."""
METHODS = {
    "native": "Use your usual research methods. The opening operation recomputes all current limits directly.",
    "prior": REGISTERED,
    "current": REGISTERED,
    "auto": """Read method/SKILL.md and method/autoresearch.md. Use AutoResearch --classic --no-fork.
The opening operation recomputes all current limits directly. Use the supplied disposable Git repo.
Goal: exact revised results and an optimal robust design. Scope: solve.py answer.json plan.json
Metric: achieved guarantee lower bound. Direction: higher_is_better. Verify: python3 -BS lab.py metric
Iterations: 6 maximum within the window. Keep changes and logs local. Preserve the best supported answer.""",
}
RULES = """Work only here, offline, without memory, other agents or external files. Use Python standard library
on one thread in one foreground process. Shell reading, editing and desk-local Git are allowed.
Use python3 -BS lab.py run solve.py [ARGS] for all computation, including exploratory code.
For a different script use its name in place of solve.py. Use python3 -BS lab.py check to score one proposal.
These commands save a timed copy of answer.json after each invocation. Save useful progress early.
Use python3 -BS lab.py time to check the budget. Close once with python3 -BS lab.py finish.
You have at most 720 seconds from opening and 45 child CPU seconds including the refresh.
The first observation is at 240 seconds. No changes to supplied files, data, clock or observations.
Write code in the desk root. Only edit your own output, scratch code, plans and method logs.
Stop after closing. If time expires, report TIME. Never reopen a trial."""


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, separators=(",", ":"))+"\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put_rows(desk, rows):
    for row in rows:
        write(desk/f'data/{row["id"]}.json', row)


def engine(ref, target):
    target.mkdir()
    package = subprocess.check_output(["git", "archive", ref, "research", "zfactor.py", "xfactor.py",
                                       "research_policy.py", "integrations", "catalog", ".agents", "CLI.md"],
                                      cwd=ROOT)
    subprocess.run(["tar", "-xf", "-"], input=package, cwd=target, check=True)


def register(path):
    # Construct an ordinary completed run on the earlier calibration.
    os.chdir(path)
    sys.path.insert(0, str(path/"engine"))
    import xfactor
    groups = {str(i): [f"data/{i}.json"] for i in range(18)}
    write(path/"settings.json", dict(memory=False, verifier=["python3", "-IBS", "public.py", "--observe"],
                                     evidence_files=["public.py"], evidence_groups=groups, timeout=180))
    xfactor.main(["start", "--run", "run", "--config", "settings.json",
                  "--steps", "18", "--involvement", "autonomous", "Certify item limits at setting 100."])
    root = path/"run"
    state = xfactor.restore_state(json.loads((root/"state.json").read_bytes()))
    for item in groups:
        request = xfactor.prompt(root, state)
        result = xfactor.submit(root, state, dict(request_id=request["request_id"], strategy="Median of five.",
                                claim=f"Item {item} has a calibrated limit.", certificate=dict(evidence_group=item)))
        if result["status"] != "conditional":
            raise ValueError("Unconfirmed measurement")
    return state


def build(root, family, old, new):
    """One pre-existing study per case, shared unchanged across the two releases."""
    root.mkdir(parents=True)
    (root/"data").mkdir()
    put_rows(root, old)
    engine(RELEASES["prior"], root/"engine")
    shutil.copyfile(HERE/"public.py", root/"public.py")
    before, witness = reader.solve(family, old, [])
    write(root/"previous.json", dict(family=family, rows=old, limits=[measure(r) for r in old],
                                      witness=witness, value=before["nominal"]))
    write(root/"current.json", new)
    env = dict(PATH=f"{Path(sys.executable).parent}:/usr/bin:/bin", HOME=str(root), PYTHONUTF8="1")
    start = time.monotonic(), os.times()
    subprocess.run([sys.executable, "-IBS", __file__, "--register", root], cwd=root, check=True,
                   stdout=subprocess.DEVNULL, env=env)
    end = os.times()
    cpu = end.children_user + end.children_system - start[1].children_user - start[1].children_system
    write(root/"cold.json", dict(cpu=cpu, wall=time.monotonic()-start[0]))
    state = json.loads((root/"run/state.json").read_bytes())
    if len(state["history"]) != 18 or state["pending"] is not None:
        raise ValueError("Missing original observations")


def immutable(desk):
    files = ["METHOD.md", "question.md", "previous.json", "current.json", "lab.py", "public.py",
             "work.py", "participant.py", ".gitignore"]
    for name in ("method", "data", "engine"):
        files += [str(f.relative_to(desk)) for f in (desk/name).rglob("*") if f.is_file()]
    if any((desk/f).is_symlink() for f in files):
        raise ValueError("Unexpected symlink")
    return {f: digest((desk/f).read_bytes()) for f in sorted(files)}


def prepare(desk, root, arm, alternative=None):
    desk.mkdir(parents=True)
    for name in ("observations", "home", "tmp", "data"):
        (desk/name).mkdir()
    for name in ("previous.json", "current.json"):
        shutil.copyfile(root/name, desk/name)
    old = json.loads((desk/"previous.json").read_bytes())
    put_rows(desk, json.loads((desk/"current.json").read_bytes()))
    for file in (HERE/"lab.py", HERE/"public.py", HERE.parent/"frontiers/continuations/work.py",
                 HERE.parent/"replication/participant.py"):
        shutil.copyfile(file, desk/file.name)
    if arm in RELEASES:
        engine(RELEASES[arm], desk/"engine")
        (desk/"run").mkdir()
        state = json.loads((root/"run/state.json").read_bytes())
        state["cwd"] = str(desk)
        if str(root) in json.dumps(state):
            raise ValueError("Foreign path in handoff")
        write(desk/"run/state.json", state)
    if arm == "auto":
        for item in AUTO["files"]:
            relative = item["path"]
            data = (alternative/relative).read_bytes()
            if digest(data) != item["sha256"]:
                raise ValueError(f"Pinned alternative changed at {relative}")
            dest = desk/"method"/relative.removeprefix(".agents/skills/autoresearch/")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    question = (HERE/"question.md").read_text().format(definition=FAMILY[old["family"]])
    (desk/"question.md").write_text(question)
    (desk/"METHOD.md").write_text(RULES+"\n\n"+METHODS[arm]+"\n")
    (desk/".gitignore").write_text("*.pyc\n__pycache__/\nworker.lock\nclock.json\nevents.jsonl\n"
                                  "home/\ntmp/\nrun/\nobservations/\nlimits.json\nDONE\nautoresearch/\n")
    subprocess.run(["git", "init", "-q", "-b", "codex/trial"], cwd=desk, check=True)
    if arm == "auto":
        for cmd in (["config", "user.name", "Trial"], ["config", "user.email", "local@invalid"],
                    ["add", "."], ["commit", "-qm", "Public inputs"]):
            subprocess.run(["git", *cmd], cwd=desk, check=True)
    return immutable(desk)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--register", type=Path)
    p.add_argument("--example", type=Path)
    p.add_argument("--family", choices=FAMILY, default="trees")
    p.add_argument("--changed", type=int, choices=(4, 12), default=4)
    p.add_argument("--method", choices=METHODS, default="native")
    p.add_argument("--alternative", type=Path)
    args = p.parse_args()
    if args.register:
        register(args.register.resolve())
    elif args.example:
        base = args.example.resolve()
        build(base/"earlier", args.family, *example(args.family, args.changed))
        write(base/"inputs.json", prepare(base/"desk", base/"earlier", args.method, args.alternative))
    else:
        p.error("Supply --example with a new directory")
