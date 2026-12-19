"""Read the pinned masked experiment only. This independent reconstruction is specific to the 96 published deliveries."""
from collections import Counter
from gzip import decompress
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
from statistics import mean

if not __debug__:
    raise SystemExit("Assertions must be enabled")
P = Path(__file__).resolve().parent


def unique(pairs):
    assert len(dict(pairs)) == len(pairs)
    return dict(pairs)


def read(name, digest):
    data = (P / name).read_bytes()
    assert sha256(data).hexdigest() == digest, name
    if name.endswith(".gz"):
        return [json.loads(line, object_pairs_hook=unique) for line in decompress(data).splitlines()]
    return json.loads(data, object_pairs_hook=unique)


lock = read("lock.json", "e541c705021096b86979c503c8257d7c7dc3ee6ece679f552e96be60b1041bf6")
ops = read("operations.json", "fae297e8c20a1dcdcebc040ef52ad255af1f6f00223362314138ca74acdb0845")
raw = read("receipts.jsonl.gz", "79e4e33f25585be45f7283d1c1d87fbbdbe6e5d56c805c44ea81d42ff4885963")
cases, plan, starts = lock["cases"], lock["allocation"], ops["starts"]
arms = ("native", "current", "prior", "auto")
ids = [a["id"] for a in plan]
records = {a["id"]: a for a in raw}
assert lock["limits"] == dict(cpu=45, early=240, wall=720)
assert len(cases) == len({c["inputs"] for c in cases.values()}) == 12
assert Counter((c["field"], c["edits"]) for c in cases.values()) == {
    (k, n): 2 for k in ("flow", "optics", "trees") for n in (4, 12)}
assert len(plan) == len(set(ids)) == len(raw) == len(records) == 96
assert set(ids) == records.keys() == starts.keys()
assert all(starts[i] < starts[j] for i, j in zip(ids, ids[1:]))
assert {(a["case"], a["arm"], a["repeat"]) for a in plan} == set(product(cases, arms, (1, 2)))


def grade(s, target):
    # A non-canonical witness may pass primary. Compare its own profile.
    f = s["submitted"]
    recovered = all(f.get(k) == target[k] for k in ("eligible", "nominal", "retained"))
    checked = "witness" in f and "best" in f and f["best"] == s.get("attained")
    optimum = checked and f["best"] == target["best"]
    optional = ("ties" not in f or f["ties"] == target["ties"]) and (
        "payoffs" not in f or f["payoffs"] == s.get("profile"))
    primary = recovered and optimum and optional and f.keys() <= target.keys()
    return int(primary), int(primary and f == target), int(recovered), int(optimum), int(checked)


def charge(finished, wall, cpu):
    return (wall, cpu) if finished and wall <= 720 and cpu <= 45 else (720, 45)


rows, counts, commitments, profiles, spans = [], Counter(), {}, {}, []
for i, a in enumerate(plan):
    c, r = cases[a["case"]], records[a["id"]]
    t = c["expected"]
    e, ss = r["events"], r["snapshots"]
    exits = e[1::2]
    assert a["wave"] == i // 4 + 1 and a["repeat"] == i // 48 + 1
    assert plan[i - i % 4]["case"] == a["case"]
    assert set(t) == set("eligible nominal retained best witness ties payoffs".split())
    assert [x["kind"] for x in e] == ["launch", "exit"] * len(exits) + ["finish"]
    assert 0 <= e[0]["elapsed"] and all(x["elapsed"] <= y["elapsed"] for x, y in zip(e, e[1:]))
    assert e[-1]["elapsed"] <= r["closed"] <= 720 and r["refreshed"]
    assert exits[0]["code"] == 0 and all(not x["forced"] and x["cpu"] >= 0 for x in exits)
    cpu = sum(x["cpu"] for x in exits)
    assert cpu <= 45 and [s["events"] for s in ss] == list(range(2, len(e), 2)) + [len(e)-1]
    assert ss[-2]["elapsed"] <= ss[-1]["elapsed"]
    for j, x in enumerate(exits):
        spans.append((x["wall"] - (x["elapsed"] - e[2*j]["elapsed"]), a["id"], j+1))
        if x["code"]:
            print("Nonzero exit", a["id"], x, "next saves", [s["elapsed"] for s in ss[j:j+2]])
    for s in ss:
        j = s["events"]
        assert e[j-1]["elapsed"] <= s["elapsed"] <= e[j]["elapsed"] and 0 < s["size"] <= 65536
        assert all(re.fullmatch("[0-9a-f]{64}", h) for h in
                   (s["commitment"], s["attained"], s["profile"], *s["submitted"].values()))
        signature = (s["submitted"], s["attained"], s["profile"], s["size"])
        assert commitments.setdefault((a["case"], s["commitment"]), signature) == signature
        witness = s["submitted"]["witness"]
        check = s["attained"], s["profile"]
        assert profiles.setdefault((a["case"], witness), check) == check
        if witness == t["witness"]:
            assert check == (t["best"], t["payoffs"])
        counts[len(s["submitted"]), grade(s, t)] += 1
    early = grade([s for s in ss if s["elapsed"] <= 240][-1], t)
    final = grade(ss[-1], t)
    hits = [s for s in ss if grade(s, t)[0]]
    first = hits[0]["elapsed"] if hits else 720
    clean = next((s["elapsed"] for s in hits if e[s["events"]-1]["code"] == 0), 720)
    wall, billed = charge(e[-1]["kind"] == "finish", r["closed"], cpu)
    rows.append(dict(**a, slot=i % 4 + 1, start=starts[a["id"]], early=early, final=final,
                     first=first, clean=clean, wall=wall, cpu=billed, opening=exits[0]["wall"],
                     open_cpu=exits[0]["cpu"], lag=wall-first, commands=len(exits),
                     setup=r["setup_wall"], setup_cpu=r["setup_cpu"], tokens=r["instructions_tokens"],
                     first_command=hits[0]["events"]//2 if hits else None, loop=r["loop_log"]))

# Inject faults into a copy of a real successful save. No input is rewritten.
s = records[ids[0]]["snapshots"][-1]
t = cases[plan[0]["case"]]["expected"]
for k in ("ties", "payoffs", "extra"):
    assert grade(dict(s, submitted=dict(s["submitted"], **{k: "0"*64})), t)[0] == 0
assert grade(dict(s, attained="0"*64), t)[0] == grade(dict(s, profile="0"*64), t)[0] == 0
assert grade(dict(s, submitted={k:v for k,v in t.items() if k not in ("ties","payoffs")}), t)[:2] == (1,0)
assert charge(False, 5, 2) == charge(True, 3, 46) == (720,45)


def means(group, fields):
    return {key: round(mean(r[key] for r in group), 6) for key in fields.split()}


print("Assignments", len(rows), "saves by field count and (primary, complete, recovery, optimum, checked)", counts)
print("Case-specific commitments",len(commitments),"witness tokens",len(profiles))
print("Reported wall longer than event span", sum(d > 0 for d, *_ in spans), "max", max(spans))
print("Largest such opening difference", max(d for d, _, j in spans if j == 1))
print("Cold totals", {k:sum(c["cold"][k] for c in cases.values()) for k in ("wall","cpu")})
for arm in arms:
    g = [r for r in rows if r["arm"] == arm]
    print(arm, {k:tuple(map(sum, zip(*(r[k] for r in g)))) for k in ("early","final")})
    n = sum(r["final"][0] for r in g)
    for k in ("wall", "cpu"):
        cost = sum(r[k] for r in g)
        print(k, cost, "per closing primary", cost/n if n else None)
    print(means(g, "first clean opening open_cpu setup setup_cpu tokens lag"))
    print("First command index", Counter(r["first_command"] for r in g), "slot", Counter(r["slot"] for r in g),
          "commands", sum(r["commands"] for r in g), "logs", sum(r["loop"] for r in g))

waves = [{r["arm"]:r for r in rows[j:j+4]} for j in range(0,96,4)]
spreads = [max(r["start"] for r in w.values()) - min(r["start"] for r in w.values()) for w in waves]
gaps = [min(r["start"] for r in y.values()) - max(r["start"] + r["wall"] for r in x.values())
        for x, y in zip(waves, waves[1:])]
print("Start spread", min(spreads), max(spreads), "inter-wave gaps", min(gaps), max(gaps))
print("Max active", max(sum(x["start"] <= r["start"] < x["start"] + x["wall"] for x in rows) for r in rows))
print("Last first hit", max(r["first"] for r in rows), "latest close", max(r["wall"] for r in rows),
      "max CPU", max(r["cpu"] for r in rows))
fields = "first wall cpu opening open_cpu lag"
deltas = [dict(case=w["current"]["case"], success=w["current"]["final"][0]-w["native"]["final"][0],
               **{k:w["current"][k]-w["native"][k] for k in ("start "+fields).split()}) for w in waves]
bycase = {k:[d for d in deltas if d["case"] == k] for k in cases}
eff = {k:mean(d["success"] for d in v) for k,v in bycase.items()}
tail = sum(abs(sum(x*y for x,y in zip(eff.values(),signs))) >= abs(sum(eff.values()))
           for signs in product((-1,1), repeat=12))
print("Pair counts", Counter(d["success"] for d in deltas), "effects", eff, "mean", mean(eff.values()), "p", tail, "/4096")
for field in ("flow", "optics", "trees"):
    print("Omit", field, mean(x for k,x in eff.items() if cases[k]["field"] != field))
for b in (1,2):
    print("Block", b, means([r for r in rows if r["repeat"] == b], "first wall cpu"))
switch = [d for v in bycase.values() if v[0]["start"]*v[1]["start"] < 0 for d in v]
for label, group in (("All",deltas),("Opposite order across repeats",switch)):
    for order in (0, -1, 1):
        subset = [d for d in group if order == 0 or d["start"]*order > 0]
        print(label, {0:"both", -1:"earlier", 1:"later"}[order], len(subset),
              "current minus native", means(subset,"start "+fields))
print("Positive paired differences", {k:sum(d[k]>0 for d in deltas) for k in fields.split()})
