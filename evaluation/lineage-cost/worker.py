"""Exercise the real evidence reader on a long deterministic chain. No solver calls."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch


def make(root, length, *, chain=True):
    from integrations import lineage

    # Independent, small certificates. Eagerly compute their version links
    # once so identical, immutable states can be handed to both readers.
    code = "raise RuntimeError('the verifier should never be invoked')\n"
    (root/"instrument.py").write_text(code)
    (root/"seed").write_text("3")
    (root/"step").write_text("17")
    hashes = {n:sha256((root/n).read_bytes()).hexdigest() for n in ("instrument.py","seed","step")}
    cfg = dict(verifier=[sys.executable,"-B","-S","instrument.py"],
               evidence_files=["instrument.py"], evidence_groups={k:[k] for k in ("seed","step")})
    rows = []
    for i in range(1,length+1):
        group = "seed" if i==1 else "step"
        parent = i-1 if chain else i//2
        value = 3 if i==1 else (17*rows[parent-1]["response"]["certificate"]["value"]+i)%65537
        inputs = {k:hashes[k] for k in ("instrument.py",group)}
        check=dict(status="partial",verified_claim=f"Residue {i} equals {value}.",detail="Recurrence",
                   evidence_sha256=inputs)
        answer=dict(request_id=f"trial-{i}",claim="Compute the next residue.",
                    certificate=dict(evidence_group=group,value=value))
        if i>1:
            previous=rows[parent-1]
            answer["depends_on"]=[parent]
            check["dependency_sha256"]={str(parent):lineage.claim_digest(previous["response"],previous["check"])}
        rows.append(dict(response=answer,check=check))
    return dict(history=rows,steps=length+1,objective="Compute the residues.",cwd=str(root),
                config=cfg,status="active",id="trial",pending=None)


def run(where, length, op, chain):
    state=make(where,length,chain=chain)
    reference = lineage.digest(state["history"])
    if op=="withdraw":
        (where/"seed").write_text("4")
    calls = files = 0
    real = xfactor.evidence_snapshot
    def hashes(directory, names):
        nonlocal calls,files
        calls += 1
        files += len(names)
        return real(directory,names)
    start=perf_counter(),process_time()
    try:
        with patch.object(xfactor,"evidence_snapshot",hashes):
            if op=="last":
                observed = xfactor.attempt_receipt(state,length)
                result = {observed["evidence_status"]:1}
                detail = observed["effective_check"].get("detail","")
                expected = {"current":1}
            else:
                output = (lineage.retest(where,state,fresh=False) if op=="retest"
                          else lineage.trace(state,root=where))
                result = dict(Counter(row["state"] for row in output["findings"]))
                detail = f'{len(output["rechecked"])} rechecked'
                expected = {"current":length} if op!="withdraw" else {"stale":1,"blocked":length-1}
    except (RecursionError, RuntimeError, ValueError) as exc:
        expected = None
        result = {type(exc).__name__:1}
        detail = str(exc)
    elapsed, cpu = perf_counter()-start[0],process_time()-start[1]
    return dict(nodes=length, shape="chain" if chain else "tree", operation=op, status=result,
                detail=detail[:220],ok=result==expected and reference==lineage.digest(state["history"]),
                ledger=reference, calls=calls, file_reads=files, wall_s=round(elapsed,6), cpu_s=round(cpu,6))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine",type=Path)
    p.add_argument("--smoke",action="store_true")
    args=p.parse_args()
    sys.path.insert(0,str(args.engine.resolve()))
    import xfactor
    from integrations import lineage

    tests = [(1200,"last",True),(256,"trace",True),(256,"withdraw",True),(96,"retest",True),
             (96,"retest",False)]
    with TemporaryDirectory() as td:
        for n,op,chain in tests[:1] if args.smoke else tests:
            print(json.dumps(run(Path(td).resolve(),n,op,chain)),flush=True)
