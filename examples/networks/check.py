"""Check a network witness or a counting bound for either supplied objective."""
from collections import deque
import json
import sys


def check(objective, certificate):
    for degree, hops in [(3, 2), (4, 3)]:
        question = (f"What is the largest number of nodes in a simple undirected network with at most "
                    f"{degree} links per node and at most {hops} hops between any two nodes?")
        if objective.strip() == question:
            break
    else:
        raise ValueError("This checker covers only the two network objectives.")

    # A shortest path has at most degree choices for its first edge and
    # cannot immediately turn back on any of the remaining edges.
    cap = 1 + degree * sum((degree - 1)**i for i in range(hops))
    metric = dict(name="maximum nodes", scope=question)
    if not isinstance(certificate, dict):
        raise ValueError("Supply a network or a Moore bound.")
    if set(certificate) == {"moore"}:
        if type(certificate["moore"]) is not int or certificate["moore"] != cap:
            raise ValueError("The proposed count does not equal the branching bound.")
        detail = f"Counting paths from one node gives at most {cap} nodes."
        return dict(status="partial", detail=detail, verified_claim=detail,
                    progress_metric=dict(metric, direction="min", value=cap, integer_bound="upper"))

    n, edges = certificate.get("nodes"), certificate.get("edges")
    if set(certificate) != {"nodes", "edges"} or type(n) is not int or not 1 <= n <= cap or not isinstance(edges, list):
        raise ValueError(f"Supply nodes (1 to {cap}) and a list of edges.")
    graph = [set() for _ in range(n)]
    for edge in edges:
        if not (isinstance(edge, list) and len(edge) == 2 and all(type(i) is int and 0 <= i < n for i in edge)):
            raise ValueError("Each edge needs two integer endpoints in range.")
        u, v = edge
        if u == v or u in graph[v]:
            raise ValueError(f"Loop or duplicate edge {u}, {v}.")
        graph[u].add(v)
        graph[v].add(u)
        if len(graph[u]) > degree or len(graph[v]) > degree:
            raise ValueError(f"Edge {u}, {v} exceeds the link limit.")

    misses = []
    for u in range(n):
        distance = {u: 0}
        queue = deque([u])
        while queue:
            v = queue.popleft()
            for w in graph[v]:
                if w not in distance:
                    distance[w] = distance[v] + 1
                    queue.append(w)
        for v in range(u + 1, n):
            if v not in distance:
                raise ValueError(f"No path connects nodes {u} and {v}.")
            if distance[v] > hops:
                misses.append((u, v, distance[v]))
    if misses:
        u, v, distance = misses[0]
        raise ValueError(f"{len(misses)} of {n*(n-1)//2} pairs exceed {hops} hops. "
                         f"Nodes {u} and {v} need {distance} hops.")

    detail = f"{n} nodes and {len(edges)} links pass all {n*(n-1)//2} pair checks."
    if n == cap:
        detail += f" The counting bound is {cap}, so this is optimal."
    return dict(status="verified" if n == cap else "partial", detail=detail, verified_claim=detail,
                progress_metric=dict(metric, direction="max", value=n, integer_bound="lower"))


if __name__ == "__main__":
    request = json.load(sys.stdin)
    try:
        result = check(request["objective"], request["response"].get("certificate"))
    except ValueError as error:
        result = dict(status="unresolved", detail=str(error))
    print(json.dumps(result))
