"""Check the old and new witnesses, finite members of the family and a false shortcut."""
from fractions import Fraction as Q
from itertools import combinations
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'thermal-limits'
DEMO = HERE.parents[2]/'examples/thermal'
original = runpy.run_path(str(OLD/'referee/verify.py'))
check = runpy.run_path(str(DEMO/'check.py'))['check']


def require(condition, detail):
    if not condition:
        raise ArithmeticError(detail)


def reconstruct(roots, params, tail):
    weights = [w**20 for w in roots]
    v, decay, x, y = original['fit'](weights[1], weights[2], sum(weights[3:]), params)
    a, b, E, F = params
    mode = [Q(1), v, -a] + [-b]*(len(roots)-3)
    edges = []
    for i, j in combinations(range(len(roots)), 2):
        if j < 3:
            edges.append({(0, 1): x, (0, 2): y, (1, 2): Q(3)}[i, j])
        elif i < 3:
            edges.append((Q(1), E, F)[i])
        else:
            edges.append(tail(i, weights[i]))
    return mode, decay, edges


def finite():
    old = json.loads((OLD/'answer.json').read_text())['certificate']
    roots = list(map(Q, old['roots']))
    params = [Q(old[k]) for k in ('a', 'b', 'E', 'F')]
    first = check(roots, *reconstruct(roots, params, lambda i, q: 16/q))
    second = check(roots, *reconstruct(roots, params, lambda i, q: Q(10)))
    require(first[1] == second[1], 'Changing the tail edge changed the gain')

    cert = json.loads((DEMO/'answer.json').read_text())['certificate']
    new = list(map(Q, cert['roots']))
    f, d = (list(map(Q, cert[k])) for k in ('mode', 'edges'))
    # Recover the parameters, then solve the original equations by a different elimination.
    fitted = reconstruct(new, (-f[2], -f[3], d[5], d[7]), lambda i, q: Q(10))
    require(fitted == (f, Q(cert['decay']), d), 'Independent reconstruction')
    third = check(new, *fitted)
    for label, (margin, gain, spread) in zip(('archive', 'one edge', 'search'), (first, second, third)):
        require(margin > Q('.00119') and gain > Q('.014'), 'Thresholds')
        print(f'{label:10} m={float(margin):.10f} G={float(gain):.10f} D={float(spread):.6f}')
    require(third[2] < 9000 < second[2] and 10*third[2] < first[2], 'Rate comparison')
    return roots, params, (first, second, third)


def family(roots, params):
    m = Q('.00119')
    for p, scale in ((2, Q(1)), (16, Q(1, 2))):
        require(scale**3 == Q(2, p), 'Cube root')
        new = roots[:3] + [scale*(Q('.650')-Q(j, 1000*(p-1)**2)) for j in range(p)]
        u = (1-Q(1, 650*(p-1)))**20
        Bp = 1/(1-m/(1+u/2))
        fit = reconstruct(new, params, lambda i, q: 16*Bp**(i-3)/q)
        margin, gain, spread = check(new, *fit, both=False)
        require(margin >= m and gain > Q('.014'), 'Reversal or triplet test failed')
        require((1-2*m/3)**(-p-1)/(1+2*m) < spread <= 1600*Bp**(p-2)/new[-1]**20,
                'Rate bounds')
        print(f'n={p+3}: checked every applicable branch, G={float(gain):.10f}')


def counterexample():
    # A local r >= B assertion is false even for an admissible triple.
    z, t, r, m = map(Q, ('.9996666', '.99999', '1.00066709', '.001'))
    B = 1/(1-2*m/3)
    b = 1/(z*r)
    require(b+1 > 1+z and b < 1, 'Expected high branch, maximum rate 1')
    _, high = original['both'](Q(1), z, z*t, Q(1), b, Q(1))
    require(high > m and B > r > B*(1+2*m*z*t)/(1+2*m*t), 'Shortcut counterexample')
    print('Simple local bound refuted. Corrected factor holds.')


if __name__ == '__main__':
    counterexample()
    roots, params, _ = finite()
    family(roots, params)
