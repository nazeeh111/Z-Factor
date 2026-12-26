"""Check or rebuild the two tables and the plot from public witness data."""
from fractions import Fraction
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT/'evaluation/astra'))
from replay import ARMS, results, display


def amplitude():
    cert = json.loads((ROOT/'examples/thermal/answer.json').read_text())['certificate']
    roots, mode = ([float(Fraction(x)) for x in cert[k]] for k in ('roots', 'mode'))

    def y(t):
        w = [r**(20*t) for r in roots]
        b = abs(sum(a*f for a, f in zip(w, mode))/sum(w))
        return 21 + (b - .026)*35000

    parts = [r'\setlength{\unitlength}{1pt}\begin{picture}(440,102)']
    def at(x, h, body):
        parts.append(r'\put(%.2f,%.2f){%s}' % (x, h, body))
    for i in range(3):
        at(34, 21+35*i, r'\color{hair}\linethickness{.5pt}\line(1,0){228}')
        at(29, 21+35*i, r'\makebox(0,0)[r]{\footnotesize %.3f}' % (.026+.001*i))
    for i in range(5):
        t = (i+1)/20
        at(34+57*i, 10, r'\makebox(0,0){\footnotesize %.2f}' % t)
        if i in (1, 2):
            at(34+57*i, 21, r'\color{hair}\line(0,1){%.2f}' % (y(t)-21))
    parts.append(r'\color{accent}\linethickness{1.25pt}')
    for j in range(12):
        x = 34+19*j
        a, b, c = (y(.05+(j+u)/60) for u in (0, .5, 1))
        parts.append(r'\qbezier(%.2f,%.2f)(%.2f,%.2f)(%.2f,%.2f)' %
                     (x, a, x+9.5, 2*b-(a+c)/2, x+19, c))
    for j in (1, 2):
        at(34+57*j, y((j+1)/20), r'\makebox(0,0){\color{ink}\large$\bullet$}')
    at(287, 53, r'\makebox(0,0)[l]{\parbox{152pt}{\color{ink}\small\raggedright'
       r'\textbf{Five-level witness}\\[3pt]Slow-mode amplitude $|b(t)|$ '
       r'against inverse temperature relative to the bath. The hotter preparation '
       r'($t=0.10$) has a smaller amplitude than the colder one ($t=0.15$).}}')
    return '\n'.join(parts+[r'\end{picture}', ''])


def tables():
    _, _, designs = runpy.run_path(str(ROOT/'evaluation/frontiers/rate-range/verify.py'))['finite']()
    lines = [r'\newcommand{\designrows}{%']
    for name, (margin, gain, spread) in zip(('Archive', 'One edge', 'Search'), designs, strict=True):
        lines.append(rf'{name} & {float(spread):,.2f} & {100*float(gain):.5f}\% & {float(margin):.8f}\\')
    lines.extend(['}', r'\newcommand{\trialrows}{%'])
    rows, totals = results()
    names = {'ruler': 'Ruler', 'area': 'Triangle area', 'scope': 'Scope',
             'disks': 'Radius sum', 'grid': 'Grid', 'sphere': 'Lattice'}
    for pair in rows:
        a, b = (display(pair[k]['value']) for k in ARMS)
        winner = {'native': 'Native', 'z': 'Z Factor', 'tie': 'Tie'}[pair['winner']]
        lines.append(rf"{names[pair['task']]} & {a} & {b} & {winner}\\")
    lines.append('}')
    for arm, label in zip(ARMS, ('Native', 'Z')):
        values = totals[arm]
        count = values['feasible']
        lines.append(rf"\newcommand{{\{label}Count}}{{{count}}}")
        lines.append(rf"\newcommand{{\{label}Total}}{{{values['seconds']:,.2f}}}")
        if count:
            lines.append(rf"\newcommand{{\{label}Time}}{{{values['seconds']/count:.2f}}}")
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    for filename, content in (('tables.tex', tables()), ('amplitude.tex', amplitude())):
        path = HERE/filename
        if sys.argv[1:] == ['--write']:
            path.write_text(content)
        elif path.read_text() != content:
            sys.exit(f'{filename} changed. Rebuild with --write and inspect.')
        print(filename, 'matches computed data')
