"""Rebuild a thermal design. Search with floats, then emit a rational witness."""
import argparse
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from zfactor import explore

START = [.999995, .988, .650, .649, .3767, .00161, 1.0013, 1.006]


def construct(z):
    # Prescribe the observable. Levels 4 and 5 share its value, so reducing
    # their mutual conductance to 10 does not change this eigenpair.
    R, S, H, L, a, b, E, F = z
    roots = [1, R, S, H, L]
    r, s, p, t = (w**20 for w in z[:4])
    u = p + t
    v = (-1 + a*s + b*u)/r
    rate = 1+r+s+u - (r*(E-1)*(-b-v) + s*(F-1)*(a-b))/b
    x = ((rate-E*u)*v - 3*s*(v+a) - E*u*b)/(v-1)
    y = (-a*rate + 3*r*(a+v) + F*u*(a-b))/(-a-1)
    return roots, [1, v, -a, -b, -b], rate, [x, y, 1, 1, 3, E, E, F, F, 10]


def score(z):
    R, S, H, L, a, b, E, F = z
    if not (1 > R > S > H > L > 0 and a > 0 and b > 0 and F > E > 1):
        return None
    roots, f, rate, edges = construct(z)
    q = [w**20 for w in roots]
    if not (f[1] < 0 and min(edges) > 0 and 0 < rate < sum(q[1:])+min(edges[:4])):
        return None

    def amplitude(power):
        weights = [w**power for w in roots]
        return sum(a*b for a, b in zip(f, weights))/sum(weights)

    if 1-abs(amplitude(2)/amplitude(3)) <= .014:
        return None
    d = dict(zip(combinations(range(5), 2), edges))
    for i, j, k in combinations(range(5), 3):
        u = q[j]/q[i]
        A, B, D = d[i, j], d[i, k], d[j, k]
        low = u*(D-B)
        high = (1-u)*(A-B) + (u+q[k]/(2*q[i]))*(D-B)
        if min(low, high) <= .00119*max(A, B, u*D):
            return None
    rates = [q[i]*edge for pair, edge in d.items() for i in pair]
    return -max(rates)/min(rates)


def change(x, other, rng):
    if rng.random() < .5:
        w = rng.uniform(-.3, 1.3)
        x = [a*w+(1-w)*b for a, b in zip(x, other)]
    radius = 10**rng.uniform(-3, -.3)
    scales = [x[0]-1, x[1]-1, .05, .05, x[4], x[5], x[6]-1, x[7]-1]
    for i in rng.sample(range(8), rng.choice((1, 1, 2, 3, 5))):
        x[i] += rng.gauss(0, radius)*scales[i]
    return x


def search(seed=1, width=12, trials=5000, checkpoint=None):
    inputs = [HERE/name for name in ('objective.txt', 'check.py', 'search.py')] if checkpoint else []
    return explore(START, change, score, trials=trials, seed=seed, width=width,
                   key=lambda z: round(z[4]*200), checkpoint=checkpoint,
                   scope="five-level rate ratio, both residuals", inputs=inputs)


def answer(z):
    roots, f, rate, edges = construct([Fraction(str(x)) for x in z])
    certificate = dict(roots=list(map(str, roots)), mode=list(map(str, f)),
                       decay=str(rate), edges=list(map(str, edges)))
    return dict(strategy="Prescribe a mode with equal upper components, reduce their mutual rate and search the remaining parameters.",
                claim="This five-level witness clears both thresholds with rate ratio below 9000.",
                certificate=certificate,
                research_check=dict(local_calculation="Only the specified finite chain and tests are at issue."))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Print all development seeds and both pool sizes")
    parser.add_argument("--checkpoint", type=Path, help="Save or resume one search here")
    parser.add_argument("--trials", type=int, help="Total proposals including saved work (default 5000)")
    args = parser.parse_args()
    if args.compare:
        if args.checkpoint or args.trials is not None:
            parser.error("--compare runs the fixed development comparison")
        for seed in range(4):
            print(seed, *(-search(seed, w).score for w in (1, 12)), flush=True)
    else:
        run = search(trials=5000 if args.trials is None else args.trials, checkpoint=args.checkpoint)
        if args.checkpoint:
            print(f"Saved {run.trials} proposals. Best rate ratio {-run.score:.6f}.", file=sys.stderr)
        if run.score > -9000:
            print(json.dumps(answer(run.best), indent=2))
        else:
            print("No candidate below 9000 yet.", file=sys.stderr)
