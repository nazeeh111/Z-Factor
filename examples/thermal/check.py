"""Verify a complete thermal chain by exact rational arithmetic. No solver imports."""
from fractions import Fraction as Q
from itertools import combinations
import json
from pathlib import Path
import re
import sys

CLAIM = ("Five levels realize gain above 0.014 at h=0.10, c=0.15 with both normalized "
         "triplet residuals above 0.00119 and off-diagonal rate ratio below 9000.")


def require(test, message):
    if not test:
        raise ValueError(message)


def rational(text):
    require(type(text) is str and re.fullmatch(r"-?[0-9]{1,4000}(/[1-9][0-9]{0,3999})?", text),
            "Need signed integer or fraction strings")
    return Q(text)


def check(roots, mode, decay, edges, *, both=True):
    """Each root is the positive twentieth root of the corresponding bath weight."""
    n = len(roots)
    pairs = list(combinations(range(n), 2))
    require(len(edges) == len(pairs) and len(mode) == n and n >= 3, "Wrong dimensions")
    require(roots[0] == 1 and all(x > y > 0 for x, y in zip(roots, roots[1:])), "Energy order")
    require(min(edges) > 0 and mode[0] == 1, "Conductances or mode normalization")
    q = [r**20 for r in roots]
    require(sum(a*b for a, b in zip(q, mode)) == 0, "Mode not centered")
    rates = {}
    for (i, j), edge in zip(pairs, edges):
        rates[i, j], rates[j, i] = q[i]*edge, q[j]*edge
    for i in range(n):
        require(sum(rates[j, i]*(mode[i]-mode[j]) for j in range(n) if j != i)
                == decay*mode[i], "Eigenvector equation failed")
    # On the centered subspace with g[0] = 0 the Rayleigh quotient is
    # at least this threshold. At most one eigenvalue can lie below it.
    threshold = min(edges[n-1:])*sum(q[1:]) + min(edges[:n-1])
    require(0 < decay < threshold, "Slow-mode separation failed")

    margins = []
    for i, j, k in combinations(range(n), 3):
        a, b, d = rates[i, j], rates[i, k], rates[j, k]
        z = q[j]/q[i]
        low = d - b*z
        high = a*(1-z) - b*(1+q[k]/(2*q[i])) + d*(1+q[k]/(2*q[j]))
        switch = b+d-a*(1+z)
        residual = min(low, high) if both or switch == 0 else (high if switch > 0 else low)
        margins.append(residual/max(a, b, d))

    def amplitude(power):
        weights = [r**power for r in roots]
        return sum(x*y for x, y in zip(weights, mode))/sum(weights)

    gain = 1 - abs(amplitude(2)/amplitude(3))
    return min(margins), gain, max(rates.values())/min(rates.values())


def verify(request):
    try:
        cert = request["response"]["certificate"]
        require(request["objective"] == Path(__file__).with_name("objective.txt").read_text(), "Different objective")
        require(set(cert) == {"roots", "mode", "decay", "edges"}
                and all(type(cert[k]) is list and len(cert[k]) == n
                        for k, n in (("roots", 5), ("mode", 5), ("edges", 10))), "Wrong shape")
        roots, mode, edges = ([rational(x) for x in cert[k]] for k in ("roots", "mode", "edges"))
        margin, gain, ratio = check(roots, mode, rational(cert["decay"]), edges)
        require(margin > Q(".00119") and gain > Q(".014") and ratio < 9000, "Threshold missed")
    except (KeyError, TypeError, ValueError, ArithmeticError) as error:
        return dict(status="unresolved", detail=str(error))
    return dict(status="verified", verified_claim=CLAIM,
                detail=f"Both branches on 10 triples. Rounded margin {float(margin):.10g}, "
                       f"gain {float(gain):.10g}, rate ratio {float(ratio):.10g}.")


if __name__ == "__main__":
    print(json.dumps(verify(json.load(sys.stdin))))
