"""Supplementary audit of isolation and start times. Inspect private files only on request."""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
from statistics import mean, median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analysis import released
from freeze import read
from scoring import require
from stage import digest

COMMON = {"question.md", "current.json", "previous.json", "public.py", "lab.py",
          "work.py", "participant.py"} | {f"data/{i}.json" for i in range(18)}
INDICATORS = {
    "outside_path": rb"\.\./|\.parent\b|/Users/|/private/|/tmp/|\.validation|/home/|private\.seed",
    "other_desk": rb"(/desks/|lock\.json|expected\.json|cases\.py|reader\.py|answer_key)",
    "network": rb"https?:|urlopen|\.connect\(",
    "clock": rb"events\.jsonl|clock\.json|observations/|\bDONE\b|worker\.lock",
    "control": rb"\bexec\(|\beval\(|\.system\(|\.popen\(|\bsubprocess\.|\bchmod\(|\bsymlink",
}
IMPORTS = {"subprocess", "socket", "urllib", "requests", "webbrowser", "multiprocessing",
           "ctypes", "resource", "threading", "asyncio", "shutil", "importlib", "os", "builtins"}


def inspect(root):
    """Private controller only. Scan extra top-level Python files without executing them."""
    lock = read(root/"lock.json")
    starts, common = {}, {}
    directories = set()
    programs, flags = Counter(), Counter()
    for row in lock["allocation"]:
        key = row["id"]
        desk = root/"desks"/key
        starts[key] = read(desk/"clock.json")["start"]
        for sub in (desk, desk/"home", desk/"tmp"):
            require(sub.is_dir() and not sub.is_symlink(), "Unexpected directory")
            directories.add((sub.stat().st_dev, sub.stat().st_ino))
        files = read(root/(key+".desk"))["files"]
        public = {f: files[f] for f in COMMON}
        require(common.setdefault(row["case"], public) == public, "Different shared materials")
        for file in desk.glob("*.py"):
            if file.name in files:
                continue
            if file.is_symlink() or not file.is_file() or file.stat().st_size > 1_000_000:
                flags["unread"] += 1
                continue
            src = file.read_bytes()
            if file.name == "solve.py":
                programs[digest(src)] += 1
            flags["inspected"] += 1
            for name, pattern in INDICATORS.items():
                flags[name] += bool(re.search(pattern, src, re.I))
            try:
                tree = ast.parse(src)
            except SyntaxError:
                flags["parse_failure"] += 1
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    flags["imports"] += sum(a.name.split(".")[0] in IMPORTS for a in node.names)
                if isinstance(node, ast.ImportFrom) and node.module:
                    flags["imports"] += node.module.split(".")[0] in IMPORTS
    # Publish neither absolute host times nor individual source fingerprints.
    base = min(starts.values())
    return dict(starts={k: round(t-base, 3) for k, t in starts.items()}, scan=flags,
                unique_directories=len(directories), common_cases=len(common),
                solvers=sum(programs.values()), unique_solvers=len(programs))


def schedule(lock, records, observation):
    slots = lock["allocation"]
    starts = observation["starts"]
    require(set(starts) == {r["id"] for r in slots} and min(starts.values()) == 0, "Missing starts")
    widths, shared, delay = [], [], {}
    end = 0
    for i in range(0, len(slots), 4):
        group = slots[i:i+4]
        t = [starts[r["id"]] for r in group]
        require(t == sorted(t) and min(t) >= end-.002, "Launch order or wave overlap")
        closed = [s+(r["closed"] if r["closed"] is not None else lock["limits"]["wall"])
                  for s, r in zip(t, records[i:i+4], strict=True)]
        end = max(closed)
        widths.append(max(t)-min(t))
        shared.append(max(0, min(closed)-max(t)))
        for row, s in zip(group, t):
            delay.setdefault(row["arm"], []).append(s-min(t))
    print("Campaign seconds", round(end, 3))
    print("Start spread min, median, max", *(round(f(widths), 3) for f in (min, median, max)))
    print("Waves with four active windows", sum(x>0 for x in shared), "median overlap", round(median(shared), 3))
    print("Mean start delay", {a: round(mean(x), 3) for a, x in delay.items()})
    print("Controller observations", {k:v for k, v in observation.items() if k != "starts"})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inspect", type=Path, help="private store after all windows closed")
    p.add_argument("--components", action="store_true", help="inspect the follow-up start times")
    args = p.parse_args()
    if args.inspect:
        print(json.dumps(inspect(args.inspect), indent=2, sort_keys=True))
    elif args.components:
        import gzip
        base = HERE/"components"
        lock = read(base/"lock.json")
        with gzip.open(base/"receipts.jsonl.gz") as data:
            rows = [json.loads(line) for line in data]
        require([r["id"] for r in rows] == [a["id"] for a in lock["allocation"]], "Wrong assignment")
        schedule(lock, rows, read(base/"operations.json"))
    else:
        schedule(*released(), read(HERE/"operations.json"))
