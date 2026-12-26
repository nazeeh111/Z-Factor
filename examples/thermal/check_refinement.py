"""Apply the original rational checker to the two new claims and their reference."""
from fractions import Fraction as Q
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
original = runpy.run_path(str(HERE/'check.py'))
rational, require = original['rational'], original['require']


def measure(c):
    require(set(c) == {'roots', 'mode', 'decay', 'edges'}, 'Unexpected witness fields')
    require(all(type(c[k]) is list and len(c[k]) == n
                for k, n in (('roots', 5), ('mode', 5), ('edges', 10))), 'Wrong shape')
    roots, mode, edges = ([rational(x) for x in c[k]] for k in ('roots', 'mode', 'edges'))
    return roots, *original['check'](roots, mode, rational(c['decay']), edges, both=True)


def verify(request):
    try:
        require(request['objective'] == (HERE/'refinement.txt').read_text(), 'Different objective')
        items = request['response']['certificate']
        require(set(items) == {'fixed', 'moved'}, 'Supply both witnesses')
        prior = json.loads((HERE/'answer.json').read_bytes())['certificate']
        roots, margin, gain, ratio = measure(prior)
        # In the old family d_23 = 3 and d_15 = 1. The ratio of these
        # two directed rates alone already attains its entire spread.
        require(ratio == 3*(roots[1]/roots[4])**20, 'Reference rate bound changed')
        details = []
        for name, limit in [('fixed', 4900), ('moved', 4360)]:
            levels, m, g, d = measure(items[name])
            require(name != 'fixed' or levels == roots, 'Fixed energies changed')
            require(m >= Q('.001192') > margin and g >= Q('.01401') > gain, 'Insufficient margin or gain')
            require(d < limit < ratio, f'{name} rate ratio missed its target')
            details.append(f'{name} ratio {float(d):.6f}, margin {float(m):.9f}, gain {float(g):.9f}')
    except (ArithmeticError, KeyError, TypeError, ValueError) as error:
        return dict(status='unresolved', detail=str(error))
    return dict(status='verified', detail='. '.join(details)+'.',
                verified_claim='Two reversible five-level witnesses give rate ratios below 4900 at fixed energies and below 4360 with free energies. Both clear the specified gain and all 20 residual tests.')


if __name__ == '__main__':
    print(json.dumps(verify(json.load(sys.stdin))))
