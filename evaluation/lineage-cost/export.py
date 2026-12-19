"""Compare one export across the public merge, shared evidence and shared indexing."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
VERSIONS = {"public": "9c2f5c4f9abd347a0f647ebce7bf5388e8bce02e",
            "evidence": "ba84f4335760f3e9a4693785aa3f39c89384103b",
            "indexed": "faa927883ee7951bff8ec28983d5bd15a121d61e"}
CASES = [(1, "chain"), (16, "chain"), (256, "tree"), (256, "chain"), (1200, "chain")]


def measure(n, shape):
    from integrations import lineage, reproduce_package
    from worker import make
    with TemporaryDirectory() as td:
        root = Path(td).resolve()
        state = make(root, n, chain=shape == "chain")
        # Two passes in opposite orders make a stale locator detectable.
        state["rechecks"] = [dict(attempt=i, revision=0, check=state["history"][i-1]["check"])
                             for order in (range(1, n+1), range(n, 0, -1)) for i in order]
        record, output = root/"state.json", root/"out.zip"
        original = json.dumps(state).encode()
        record.write_bytes(original)
        start = process_time(), perf_counter()
        reproduce_package.export(root, output, attempt=n)
        cpu, wall = process_time()-start[0], perf_counter()-start[1]
        with ZipFile(output) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            refs = [s["source_record"] for s in manifest.get("support", [])] + [manifest["source_record"]]
            expected = list(range(1, n+1)) if shape == "chain" else [1 << i for i in range(n.bit_length())]
            if ([(r["attempt"], r["recheck"]) for r in refs] != [(i, 2*n-i+1) for i in expected]
                    or archive.testzip() or record.read_bytes() != original):
                raise ValueError("Wrong support, unreadable package or changed history")
        if n > 1:
            (root/"seed").write_text("withdrawn")
            try:
                reproduce_package.export(root, root/"bad.zip", attempt=n)
            except ValueError as error:
                if "pending rechecks" not in str(error):
                    raise
            else:
                raise ValueError("Accepted stale support")
            if (root/"bad.zip").exists() or record.read_bytes() != original:
                raise ValueError("Published stale result or changed history")
        return dict(ledger=lineage.digest(state["history"]), package=sha256(output.read_bytes()).hexdigest(),
                    cpu_s=round(cpu, 6), wall_s=round(wall, 6))


def compare():
    rows, order = [], list(VERSIONS)
    with TemporaryDirectory() as td:
        for method, ref in VERSIONS.items():
            source = Path(td)/method
            source.mkdir()
            data = subprocess.check_output(["git", "archive", ref, "xfactor.py", "research_policy.py",
                                            "integrations", "catalog"], cwd=HERE.parents[1])
            subprocess.run(["tar", "-xf", "-"], input=data, cwd=source, check=True)
        for trial in range(3):
            for method in order[trial:] + order[:trial]:
                cmd = [sys.executable, "-IBS", __file__, Path(td)/method]
                values = json.loads(subprocess.check_output(cmd))
                if rows and [(v["ledger"], v["package"]) for v in values] != rows[0]["identity"]:
                    raise ValueError("Different input histories or exported bytes")
                rows.append(dict(method=method, values=values, identity=[(v["ledger"], v["package"]) for v in values]))
                print(json.dumps(dict(trial=trial+1, method=method, results=values)), flush=True)
    for i, case in enumerate(CASES):
        for method in VERSIONS:
            group = [r["values"][i] for r in rows if r["method"] == method]
            print(*case, method, *(median(v[key] for v in group) for key in ("cpu_s", "wall_s")), file=sys.stderr)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        compare()
    else:
        sys.path[:0] = [str(Path(sys.argv[1]).resolve()), str(HERE)]
        print(json.dumps([measure(*case) for case in CASES]))
