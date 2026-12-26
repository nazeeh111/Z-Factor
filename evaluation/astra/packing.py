"""Render both square packings from the literal, independently checked witnesses."""
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from grade import score


def diagram():
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="566" viewBox="0 0 960 566" role="img" aria-labelledby="packing-title packing-desc">
<title id="packing-title">Two verified packings of 26 disks</title>
<desc id="packing-desc">In identical unit squares, lines join disks separated by at most one millionth of the side length.</desc>
<rect width="960" height="566" fill="#071d48"/>
<g font-family="Helvetica Neue,Arial,sans-serif" fill="#ffffff">''']
    for slot, left, label in (('04', 36, 'Astra 6.3'), ('03', 504, 'Astra 6.3 + Z Factor')):
        raw = (HERE/'results'/slot/'certificate.json').read_bytes()
        total = score('disks', raw)
        disks = json.loads(raw)['disks']
        parts.append(f'<g transform="translate({left} 0)">')
        parts.append(f'<text x="0" y="46" font-size="26" font-weight="bold">{label}</text>')
        parts.append('<g transform="translate(0 490) scale(420 -420)" stroke-width=".003">')
        parts.append('<rect width="1" height="1" fill="#0e2a5c" stroke="#bbd9fb"/>')
        for x, y, r in disks:
            parts.append(f'<circle cx="{x:.8f}" cy="{y:.8f}" r="{r:.8f}" fill="#193f84" stroke="#92ceff"/>')
        near = []
        for (x, y, r), (a, b, s) in combinations(disks, 2):
            if (a-x)**2+(b-y)**2 <= (r+s+1e-6)**2:
                near.append(f'M{x:.6f} {y:.6f}L{a:.6f} {b:.6f}')
        parts.append(f'<path d="{"".join(near)}" stroke="#70a1f4" stroke-width=".0024"/>')
        for x, y, _ in disks:
            parts.append(f'<circle cx="{x:.6f}" cy="{y:.6f}" r=".007" fill="#e6ff72"/>')
        parts.append('</g>')
        parts.append(f'<text x="0" y="535" font-size="23">Sum of radii  <tspan dx="6" fill="#e6ff72" font-weight="bold">{float(total):.9f}</tspan></text>')
        parts.append('</g>')
    return '\n'.join(parts+['</g>', '</svg>', ''])


if __name__ == '__main__':
    path = HERE/'packing.svg'
    if sys.argv[1:] == ['--write']:
        path.write_text(diagram())
    elif path.read_text() != diagram():
        sys.exit('Run packing.py --write to update the figure.')
