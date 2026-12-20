"""Desk utility. The common archived meter limits foreground computation."""
import fcntl
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import work
from participant import capture
from public import read

BUDGET = 720
CPU = 45


def write(path, obj):
    with Path(path).open("x") as out:
        print(json.dumps(obj, sort_keys=True, allow_nan=False), file=out)


def snapshot(clock, label):
    # A late observation earns no time even if the source file was modified earlier.
    raw = capture(Path("answer.json"), 65536, clock["utc_ns"])
    if raw is None:
        raw = b""
    monitor = Path("observations")
    with (monitor/"answers.jsonl").open("a") as out:
        print(json.dumps(dict(label=label, answer=raw.hex(), elapsed=time.monotonic()-clock["start"],
                              events=work.digest(Path("events.jsonl").read_bytes()))), file=out)


def refresh():
    # Both routes have the same published row data and supply the same view.
    if Path("engine").exists():
        import subprocess
        p = subprocess.run([sys.executable, "-IBS", "engine/research", "--retest", "run", "--claims"],
                           check=True, stdout=subprocess.PIPE)
        result = json.loads(p.stdout)
        if result["counts"] != {"current": 18} or result["remaining"] != 0:
            raise ValueError("Incomplete handoff")
        limits = []
        for i, row in enumerate(result["findings"]):
            prefix = f"Item {i} has limit "
            if row["status"] != "conditional" or not row["statement"].startswith(prefix):
                raise ValueError("Unrecognized measurement")
            limits.append(int(row["statement"][len(prefix):-1]))
        write("observations/refresh.json", dict(selected=result["rechecked"], size=len(p.stdout)))
    else:
        import subprocess
        p = subprocess.run([sys.executable, "-IBS", "public.py", "--refresh"],
                           check=True, stdout=subprocess.PIPE)
        limits = json.loads(p.stdout)
        write("observations/refresh.json", dict(selected=list(range(1,19)), size=len(p.stdout)))
    write("limits.json", limits)
    items = [read(f"data/{i}.json") for i in range(18)]
    initial = sorted((r["cost"], r["id"]) for r in items if limits[r["id"]] >= 100)[:6]
    write("answer.json", dict(witness=sorted(i for _, i in initial)))
    if Path("method").is_dir():
        subprocess.run(["git", "add", "answer.json"], check=True)
        subprocess.run(["git", "commit", "-qm", "Initial feasible design"], check=True)
    print("Updated limits by ID", limits, flush=True)


def launch(args):
    root = Path.cwd()
    os.environ.clear()
    os.environ.update(PATH=f"{Path(sys.executable).parent}:/usr/bin:/bin", LANG="C", LC_ALL="C",
                      HOME=str(root/"home"), TMPDIR=str(root/"tmp"), PYTHONUTF8="1")
    with Path("worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args == ["start"]:
            write("clock.json", dict(utc_ns=time.time_ns(), start=time.monotonic(), budget=BUDGET, cpu=CPU))
            clock = read("clock.json")
            for name in ("METHOD.md", "question.md"):
                print(Path(name).read_text(), flush=True)
            code = work.run([sys.executable, "-IBS", "lab.py", "_refresh"], clock, CPU)
            if code:
                print("Refresh failed. Reconstruct from data/. All other evidence remains available.")
            if Path("answer.json").exists():
                snapshot(clock, "initial")
        else:
            clock = read("clock.json")
            usage = work.meter(Path("events.jsonl").read_bytes(), cap=CPU)
            remaining = CPU - usage["cpu_s"]
            if (Path("DONE").exists() or usage["active_since"] is not None or usage["censored"]
                    or remaining <= 0 or time.monotonic() >= clock["start"]+BUDGET):
                raise ValueError("Closed window")
            if args == ["finish"]:
                snapshot(clock, "finish")
                work.event("finish", clock)
                write("DONE", dict(elapsed=time.monotonic()-clock["start"]))
                print("CLOSED")
                return 0
            if args and args[0] == "run" and len(args) >= 2:
                cmd = [sys.executable, "-BS", *args[1:]]
            elif args == ["check"]:
                cmd = [sys.executable, "-IBS", "public.py"]
            elif args == ["metric"]:
                cmd = [sys.executable, "-IBS", "public.py", "--metric"]
            elif args == ["time"]:
                cmd = None
            else:
                raise ValueError("Use start, run SCRIPT.py [ARGS], check, metric, time or finish.")
            code = work.run(cmd, clock, remaining) if cmd else 0
            if cmd:
                snapshot(clock, args[0])
        print(f"{BUDGET-time.monotonic()+clock['start']:.2f} wall seconds left.", file=sys.stderr)
        return code


if __name__ == "__main__":
    if sys.argv[1:] == ["_refresh"]:
        refresh()
    else:
        sys.exit(launch(sys.argv[1:]))
