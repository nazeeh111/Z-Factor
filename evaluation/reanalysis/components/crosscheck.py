"""Independent replay of the masked standby packet. Specific to the 48 released records."""
import gzip, hashlib, json, re
from collections import Counter
from copy import deepcopy
from itertools import product
from pathlib import Path
from statistics import mean, median

if not __debug__:
    raise SystemExit("Run without -O so that the evidence checks execute")
root = Path(__file__).resolve().parent
arms = ("D", "DS", "R", "RS")
fields = set("eligible nominal retained best witness ties payoffs".split())
U = 1_000_000

def unique(pairs):
    assert len(dict(pairs)) == len(pairs), "duplicate key"
    return dict(pairs)

def load(name, digest):
    data = (root / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest
    read = lambda s: json.loads(s, object_pairs_hook=unique)
    return list(map(read, gzip.decompress(data).splitlines())) if name.endswith(".gz") else read(data)

lock = load("lock.json", "fedff86e69a92ba4fbd6db5c7969b318c3b92c9ce37131008e222daa4227ea50")
ops = load("operations.json", "af2bf0829d53c54bbc63a8785762c48d2337afd4206e74cc5084fde06e91af7d")
rows = load("receipts.jsonl.gz", "4bb508166c6e7ed5e4db09c167f66bc8208cf507a7e3fbf7dd7b66e594a65f7b")
cases, schedule, starts = lock["cases"], lock["allocation"], ops["starts"]
assert lock["limits"] == {"wall":240, "cpu":45}

def group(assign, records):
    ids = [a["id"] for a in assign]
    assert len(set(ids)) == len(ids) == len(records) == 48
    assert set(ids) == set(starts) == {r["id"] for r in records}
    assert [starts[k] for k in ids] == sorted(set(starts.values()))
    assert set(cases) == {f"{f}-{e}-{i}" for f,e,i in product(("flow","trees","optics"),(4,12),(1,2))}
    assert len({v["inputs"] for v in cases.values()}) == 12
    index = {r["id"]:r for r in records}
    groups = {}
    for i in range(0,48,4):
        q = assign[i:i+4]
        c = q[0]["case"]
        assert c not in groups and all(a["case"] == c and a["wave"] == 1+i//4 for a in q)
        assert set(a["arm"] for a in q) == set(arms)
        assert c.startswith(f'{cases[c]["field"]}-{cases[c]["edits"]}-')
        groups[c] = [index[next(a["id"] for a in q if a["arm"]==b)] for b in arms]
    return groups

def grade(f, target):
    v = f["submitted"]
    assert set(target) == fields and set(v) <= fields and 0 < f["size"] <= 65536
    for h in [*v.values(),*target.values(),f["commitment"],f["attained"],f["profile"]]:
        assert re.fullmatch("[0-9a-f]{64}",h)
    ok = all(v[k] == target[k] for k in ("eligible","nominal","retained","ties") if k in v)
    ok &= "payoffs" not in v or v["payoffs"] == f["profile"]
    ok &= "best" not in v or ("witness" in v and v["best"] == f["attained"])
    joint = ok and fields-{"ties","payoffs"} <= set(v) and v["best"] == target["best"]
    return joint, joint and v == target, not ok

def observe(frames,target):
    # Eligibility by time follows prefix validation. Late copies carry no answer credit.
    eligible = [f for f in frames if f["elapsed"] <= 240]
    grades = [grade(f,target) for f in eligible]
    first = next((round(f["elapsed"]*U) for f,g in zip(eligible,grades) if g[0]),240*U)
    return first,grades

def replay(r, target):
    events, frames = r["events"], r["snapshots"]
    assert r["refreshed"] and events and events[-1]["kind"] == "finish"
    assert len(events) == 2*len(frames)-1 and 0 < r["closed"] <= 240
    last = cpu = 0
    spans = []
    for i,f in enumerate(frames[:-1]):
        start,end = events[2*i:2*i+2]
        assert (start["kind"],end["kind"]) == ("launch","exit") and not end["forced"]
        assert last <= start["elapsed"] <= end["elapsed"] <= f["elapsed"] and f["events"] == 2*i+2
        assert 0 <= end["wall"] <= end["elapsed"]-last and 0 <= end["cpu"]
        cpu += end["cpu"]
        spans.append(end["wall"]-(end["elapsed"]-start["elapsed"]))
        last = f["elapsed"]
    assert cpu <= 45 and frames[-1]["events"] == len(events)-1
    assert last <= frames[-1]["elapsed"] <= events[-1]["elapsed"] <= r["closed"]
    return (*observe(frames,target), cpu, spans)

def rejected(fn,*args):
    try: fn(*args)
    except AssertionError: return
    raise RuntimeError("invalid record accepted")

groups = group(schedule,rows)
rejected(group,schedule,rows[:-1]+[rows[0]])
rejected(group,[schedule[0],dict(schedule[1],arm=schedule[0]["arm"]),*schedule[2:]],rows)
rejected(unique,[("best",1),("best",2)])
sample = rows[0]
target = cases[next(a["case"] for a in schedule if a["id"]==sample["id"])]["expected"]
for kind in ("missing","duplicate","late","early","forced","overcpu","active"):
    copy = deepcopy(sample)
    f, e = copy["snapshots"], copy["events"]
    if kind == "missing": f.pop()
    if kind == "duplicate": f[1] = f[0]
    if kind == "late": f[-1]["elapsed"] = copy["closed"]+1
    if kind == "early": f[1]["elapsed"] = e[3]["elapsed"]-0.1
    if kind == "forced": e[1]["forced"] = True
    if kind == "overcpu": e[1]["cpu"] = 46
    if kind == "active": e.pop()
    rejected(replay,copy,target)
for key in ["ties","payoffs","best"]:
    f = deepcopy(sample["snapshots"][-1])
    f["submitted"][key] = "0"*64
    assert grade(f,target) == (False,False,True)
f = deepcopy(sample["snapshots"][-1])
del f["submitted"]["ties"]
assert grade(f,target) == (True,False,False)
hit = sample["snapshots"][1]
miss = sample["snapshots"][0]
assert observe([miss,dict(hit,elapsed=240.0000001)],target)==(240*U,[(False,False,False)])
assert observe([miss,dict(hit,elapsed=240)],target)[1][-1][0]
assert observe([hit,dict(miss,elapsed=240.0000001)],target)[1][-1][0]
first, gs = observe([hit,dict(miss,elapsed=239)],target)
assert first == round(hit["elapsed"]*U) and not gs[-1][0]
print("guards passed, including missing, duplicated and ineligible observations")

results, costs, spans, gaps, exposure, stagger, offset = {}, {a:Counter() for a in arms}, [], [], [], [], []
last_close = None
raw, witness = {}, {}
for c,q in groups.items():
    assert len({r["snapshots"][0]["submitted"]["witness"] for r in q}) == 1
    t = [starts[r["id"]] for r in q]
    end = [s+r["closed"] for s,r in zip(t,q)]
    if last_close is not None: gaps.append(min(t)-last_close)
    last_close = max(end)
    exposure.append(min(end)-max(t))
    stagger.append(max(t)-min(t))
    offset.append((t[1]+t[3]-t[0]-t[2])/2)
    waits = []
    for a,r in zip(arms,q):
        wait, grades, cpu, delta = replay(r,cases[c]["expected"])
        spans.extend(delta)
        for f in r["snapshots"]:
            data = (f["size"],f["submitted"],f["attained"],f["profile"])
            assert raw.setdefault((c,f["commitment"]),data) == data
            assert witness.setdefault((c,f["submitted"]["witness"]),data[2:]) == data[2:]
        assert set(r["snapshots"][0]["submitted"]) == {"witness"}
        assert grades[0] == (False,False,False) and all(g==(True,True,False) for g in grades[1:])
        waits.append(wait)
        opening = r["events"][1]
        costs[a].update(dict(n=1,wait=wait/U,wall=r["closed"],cpu=cpu,openwall=opening["wall"],
            opencpu=opening["cpu"],setupwall=r["setup_wall"],setupcpu=r["setup_cpu"],
            tokens=r["instructions_tokens"],bytes=r["instructions_bytes"],commands=len(delta),
            failed=sum(e.get("code",0)!=0 for e in r["events"]),hits=any(g[0] for g in grades),
            joint=grades[-1][0],complete=grades[-1][1],unsupported=sum(g[2] for g in grades)))
    d,ds,r,rs = waits
    results[c] = (d-ds+r-rs,d+ds-r-rs,2*(r-rs-d+ds))
    print(c,*[x/U for x in waits],*[x/(2*U) for x in results[c]])
print("unique answer commitments and witnesses",len(raw),len(witness))
print("max closure time, max CPU",max(r["closed"] for r in rows),max(sum(e.get("cpu",0) for e in r["events"]) for r in rows))
for labels in (("D","R"),("DS","RS"),("D","DS"),("R","RS")):
    print(labels,"mean first, opening wall and CPU",*[mean(costs[b][key]/12 for b in labels) for key in ("wait","openwall","opencpu")])
x = [v[0] for v in results.values()]
null = Counter(sum(a*b for a,b in zip(x,s)) for s in product((-1,1),repeat=len(x)))
assert sum(null.values()) == 4096 and all(null[k]==null[-k] for k in null)
print("observed numerator, distinct sums, maximum mean, ties, tail",sum(x),len(null),max(null)/(24*U),
      sum(v for k,v in null.items() if abs(k)==abs(sum(x))),sum(v for k,v in null.items() if abs(k)>=abs(sum(x))))
for drop in ("none","flow","trees","optics"):
    print("omit",drop,*[mean(col)/(2*U) for col in zip(*(v for c,v in results.items() if not c.startswith(drop)))])
for a,tot in [*costs.items(),("all",sum(costs.values(),Counter()))]:
    print(a,{k:round(v,8) for k,v in tot.items()})
    print("means",{k:round(v/tot["n"],8) for k,v in tot.items() if k in ("wait","wall","cpu","openwall","opencpu","bytes","tokens")})
print("cold wall, cpu",*[sum(c["cold"][k] for c in cases.values()) for k in ("wall","cpu")])
print("stagger, overlap (min/median/max)",[(min(s),median(s),max(s)) for s in (stagger,exposure)])
print("min between-wave gap, mean display delay, wall excess count and max",min(gaps),mean(offset),sum(s>0 for s in spans),max(spans))
