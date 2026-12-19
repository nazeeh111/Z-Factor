"""Exact enumeration for the eight-vertex path. Run with python3 -IBS seven.py."""
from collections import Counter
from itertools import combinations as choose

rows = [(0,1,6,6),(1,0,5,6),(2,4,7,2),(3,2,6,3),(4,2,5,7),
        (5,0,6,2),(6,5,7,7),(8,0,7,4),(10,3,7,5),(12,3,5,5),
        (13,0,3,6),(15,0,4,4),(16,4,6,2),(17,1,7,3)]
ids = tuple(i for i,u,v,c in rows)
cost = {i:c for i,u,v,c in rows}
edges = [(u,u+1,None) for u in range(7)] + [(u,v,i) for i,u,v,c in rows]

# Count each tree once, classified by its exact sorted tuple of extras.
def tree(es):
    labels = list(range(8))
    for u,v,_ in es:
        a,b = labels[u], labels[v]
        if a == b:
            return False
        labels = [a if x == b else x for x in labels]
    return True

counts = Counter(tuple(i for u,v,i in es if i is not None)
                 for es in choose(edges,7) if tree(es))
f = {s:sum(counts[a] for k in range(7) for a in choose(s,k))
     for s in choose(ids,6) if sum(cost[i] for i in s) <= 29}

def outside(s):
    return tuple(i for i in ids if i not in s)

def table(s):
    pairs = list(choose(outside(s),2))
    result = {}
    for loss in choose(s,2):
        keep = tuple(i for i in s if i not in loss)
        result[loss] = {p:f.get(tuple(sorted(keep+p)),0) for p in pairs}
    return result

def score(s,t,h):
    pairs = list(choose(h,2))
    return min(f[s], *(max((row[p] for p in pairs),default=0)
                       for row in t.values()))

# A standby restriction can only reduce the unrestricted recovery score.
best = three = -1
wins, wins3 = [], []
for s in sorted(f,key=f.get,reverse=True):
    if f[s] < min(best,three):
        break
    t = table(s)
    full = min(f[s], *(max(row.values()) for row in t.values()))
    if full > best:
        best,wins = full,[]
    if full == best:
        wins.append(s)
    if full >= three:
        for h in choose(outside(s),3):
            value = score(s,t,h)
            if value > three:
                three,wins3 = value,[]
            if value == three:
                wins3.append((s,h))

assert len(f) == 2406 and best == 600 and wins == [(0,1,2,3,8,13)]
assert three == 591 and len(wins3) == 13 and len({s for s,h in wins3}) == 7
assert ((1,2,3,4,10,13),(5,8,17)) in wins3
print("Feasible originals",len(f))
print("Unrestricted:",best,len(wins),wins)
print("Three standbys:",three,len(wins3),sorted(wins3))
for s in wins:
    t = table(s)
    print("Original, cost and f:",s,sum(cost[i] for i in s),f[s])
    for k in range(9):
        ok = [h for h in choose(outside(s),k) if score(s,t,h)==best]
        if ok:
            print("Minimum standbys:",k,len(ok),ok)
            break
    assert ok == [(4,6,10,12,15,16,17)] and k == 7 and f[s] == 687
    for loss,forced,peak,next_best in (
        ((0,3),(4,17),631,576), ((1,2),(6,16),615,589),
        ((1,13),(12,15),638,595), ((2,3),(10,16),604,578)
    ):
        assert t[loss][forced] == peak and max(v for p,v in t[loss].items() if p != forced) == next_best
    print("Loss, witness pair, score, second-highest unrestricted score")
    for loss,row in t.items():
        pair = max(choose(ok[0],2),key=row.get)
        print(loss,pair,row[pair],sorted(row.values(),reverse=True)[1])
