"""Measure the checkout and verify identical native requests from every installation.

Check out a pinned revision or test a branch only at its expected SHA. By default exercise local clones,
including a local server that supports filters. Use an explicit --remote
to obtain end-to-end network measurements. Requires Git and Python 3.10+.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import json
import resource
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
CASES=("complete","shallow","sparse")
PARTS=(".agents","catalog","integrations","docs","examples")
QUESTION="Are the corrected interval endpoints still sharp?"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def elapsed():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.monotonic(), r.ru_utime+r.ru_stime


def duration(start):
    return [round(a-b,6) for a,b in zip(elapsed(),start)]


def git(cwd,*args):
    return subprocess.run(["git",*args],cwd=cwd,capture_output=True,text=True,check=True,
                          stdin=subprocess.DEVNULL,timeout=300).stdout.strip()


def size(path):
    files=[p for p in path.rglob("*") if p.is_file() and not p.is_symlink()]
    working=[f for f in files if f.relative_to(path).parts[0]!=".git"]
    return dict(work_files=len(working),work_bytes=sum(p.stat().st_size for p in working),
                total_bytes=sum(p.stat().st_size for p in files),pack_bytes=sum(
                p.stat().st_size for p in (path/".git/objects/pack").glob("*.pack")))


def measure(kind, branch, sha, url, target, item, expand):
    work=target/"project with spaces"
    engine=work/".z-factor/engine"
    engine.parent.mkdir(parents=True)
    args=(["clone","--single-branch","--branch",branch] if branch
          else ["clone","--revision="+sha])
    if kind!="complete":
        args+=["--depth=1"]
    if kind=="sparse":
        args+=["--filter=blob:none","--sparse"]
    if url is None:
        args.extend(["--no-local","--upload-pack=git -c uploadpack.allowFilter=true upload-pack"])
        url=str(ROOT)
    start=elapsed()
    git(work,*args,url,str(engine))
    if kind=="sparse":
        git(engine,"sparse-checkout","set",*PARTS)
    item["clone_s"]=duration(start)
    item.update(size(engine))
    require(git(engine,"rev-parse","HEAD")==sha,"Branch changed during measurement")
    require((engine/"evaluation").exists()==(kind!="sparse"),"Unexpected working tree")
    def launch(*params):
        return json.loads(subprocess.run([sys.executable,"-B","-S",engine/"research",*params],
                          cwd=work,text=True,stdin=subprocess.DEVNULL,capture_output=True,check=True,
                          timeout=180).stdout)
    start=elapsed()
    for host in ("codex","opencode","claude-code"):
        setup=launch("--setup","--project",".","--host",host,"--involvement","autonomous",
                     "--knowledge","isolated","--no-vault","--stack-tool","none")
        require((work/setup["skill"]).samefile(engine/".agents/skills/z-factor"),"Wrong registration")
        require(not {"study","learning","study_open"}&setup.keys(),"Obsolete setup keys")
    run=work/"research-runs"/"pending"
    packet=launch("--native","--run",run,QUESTION)
    paths=[run/"state.json",run/"runtime.json",work/".z-factor"/"preferences.json"]
    saved=[p.read_bytes() for p in paths]
    require(packet==launch("--resume",run/"state.json") and saved==[p.read_bytes() for p in paths],
            "First response or checkpoint changed")
    require(packet["objective"]==QUESTION and packet["remaining"]==4 and not packet["related"],
            "Unexpected opening")
    item["exercise_s"]=duration(start)
    request_id=packet.pop("request_id")
    item["opening"]=sha256(json.dumps(packet,sort_keys=True).encode()).hexdigest()
    if expand and kind=="sparse":
        start=elapsed()
        git(engine,"sparse-checkout","disable")
        git(engine,"fetch","--unshallow")
        require(git(engine,"rev-parse","--is-shallow-repository")=="false" and
                (engine/"evaluation").is_dir() and (engine/"tests").is_dir(),
                "Incomplete checkout after expansion")
        require(git(engine,"rev-parse","HEAD")==sha, "Expansion moved the checkout")
        subprocess.run([sys.executable,"-B","-S",engine/"examples/plug-in/test.py"],cwd=work,
                       stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=180)
        require(packet | {"request_id":request_id} == launch("--resume",run) and
                saved==[p.read_bytes() for p in paths], "Opening changed after expansion")
        item["expand_s"]=duration(start)
    item["success"]=True


def run(args):
    head=args.sha or git(ROOT,"rev-parse","HEAD")
    require(len(head)==40 and all(c in "0123456789abcdef" for c in head),"Supply a full commit ID")
    require(not args.remote or args.sha,"Remote needs an exact SHA")
    branch=args.branch or (None if args.sha else git(ROOT,"branch","--show-current") or None)
    base=dict(head=head,branch=branch,remote=args.remote,git=git(ROOT,"--version"),
              method="wall then child CPU seconds")
    rows=[]
    if args.keep:
        args.keep.mkdir()
    with args.output.open("x") as log:
        for trial in range(args.rounds):
            for j in range(len(CASES)):
                kind=CASES[(trial+j)%len(CASES)]
                item=dict(base,trial=trial,position=j,kind=kind,success=False)
                t=elapsed()
                try:
                    dest=(nullcontext(args.keep.resolve()/f"{trial}-{kind}") if args.keep
                          else tempfile.TemporaryDirectory(prefix="z-factor-install-"))
                    with dest as d:
                        measure(kind,branch,head,args.remote,Path(d),item,args.expand)
                except (OSError,ValueError,subprocess.SubprocessError) as exc:
                    item.update(success=False,error=type(exc).__name__)
                    print("Failed",kind,str(exc)[:175],str(getattr(exc,"stderr",""))[:200],file=sys.stderr)
                item["total_s"]=duration(t)
                print(json.dumps(item,sort_keys=True),file=log,flush=True)
                print(trial,kind,item["success"],item.get("total_bytes"),item.get("clone_s"),flush=True)
                rows.append(item)
    require(all(r["success"] for r in rows),"One or more installs failed")
    require(len({r["opening"] for r in rows})==1,"Different opening packets")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--keep",type=Path,help="Retain each tested install in this new folder")
    p.add_argument("--expand",action="store_true",help="Also restore the full checkout and check the pending run again")
    p.add_argument("--branch")
    p.add_argument("--sha",help="Full commit ID. Without --branch, requires git clone --revision support.")
    p.add_argument("--remote")
    p.add_argument("--rounds",type=int,choices=(1,3),default=1)
    run(p.parse_args())
