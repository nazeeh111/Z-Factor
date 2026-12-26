"""Release one fixed conductance and build two five-level witnesses exactly."""
from fractions import Fraction as Q
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def zero(line):
    """Solve an affine equation by evaluating it at zero and one."""
    intercept = line(0)
    return intercept / (intercept - line(1))


def construct(roots, a, margin=Q(".001192"), gain=Q(".01401")):
    _, r, s, p, t = [w**20 for w in roots]
    u = p+t

    def mode(b):
        # Center the mode with respect to the bath.
        return [1, (-1+a*s+b*u)/r, -a, -b, -b]

    def amplitude(power, b):
        weights = [w**power for w in roots]
        return sum(x*y for x, y in zip(mode(b), weights))/sum(weights)

    b = zero(lambda z: amplitude(2, z) - (1-gain)*amplitude(3, z))
    f = mode(b)
    v = f[1]
    x = t/r  # Tie q_2 d_12 to q_5 d_15.
    E = 1/(r*(1-margin))

    def tail(D):
        # Select F so that the low residual on (2,3,4) is margin times q_2 D.
        F = E + margin*D*r/s
        decay = 1+r+s+u - (r*(E-1)*(-b-v)+s*(F-1)*(a-b))/b
        return F, decay

    # The equation at level 2 now determines d_23. The old search fixed it at 3.
    D = zero(lambda z: (tail(z)[1]-E*u)*v - z*s*(v+a) - E*u*b - x*(v-1))
    F, decay = tail(D)
    y = (-a*decay + D*r*(a+v) + F*u*(a-b))/(-a-1)
    edges = [x, y, 1, 1, D, E, E, F, F, 10]
    return dict(roots=list(map(str, roots)), mode=list(map(str, f)),
                decay=str(decay), edges=list(map(str, edges)))


def answer():
    previous = json.loads((HERE/'answer.json').read_bytes())['certificate']
    fixed = construct(list(map(Q, previous['roots'])), Q('.221'))
    moved = construct(list(map(Q, ('1', '.9999999', '.985', '.6773', '.6772'))), Q('1/4'))
    return dict(strategy="Free the conductance between levels 2 and 3. Solve for it using the desired gain and a tie between two small rates.",
                claim="Two explicit designs narrow the transition rates, one keeping the original energies.",
                certificate=dict(fixed=fixed, moved=moved),
                research_check=dict(local_calculation="Finite witnesses at the specified temperatures."))


if __name__ == '__main__':
    print(json.dumps(answer(), indent=2))
