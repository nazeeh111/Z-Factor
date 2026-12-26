"""Check submitted data only. Never import or execute a solver."""
from fractions import Fraction
from itertools import combinations, permutations
import json
from math import prod


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "duplicate key")
    return obj


def number(s):
    mantissa, _, exponent = s.lower().partition("e")
    require(len(mantissa) <= 256 and abs(int(exponent or 0)) <= 256, "number outside format")
    return Fraction(s)


def integers(row, n, upper=None):
    require(type(row) is list and len(row) == n and all(
        type(x) is int and x >= 0 and (upper is None or x < upper)
        for x in row), "invalid integer coordinates")


def determinant(rows):
    # Subtract the first lifted point before expanding the remaining 4x4 minor.
    def lift(point):
        return (*point, sum(x*x for x in point))
    base = lift(rows[0])
    a = [tuple(x-y for x, y in zip(lift(p), base)) for p in rows[1:]]
    return sum(sign * prod(row[i] for row, i in zip(a, perm)) for sign, perm in TERMS)


TERMS = [((-1)**sum(a > b for a, b in combinations(perm, 2)), perm)
         for perm in permutations(range(4))]


def score(problem, raw):
    obj = json.loads(raw, parse_float=number, object_pairs_hook=unique,
                     parse_constant=lambda x: require(False, "non-finite value"))
    field = {'scope': 'rows', 'ruler': 'basis', 'disks': 'disks'}.get(problem, 'points')
    fields = {field, 'n', 'k'} if problem == 'scope' else {field}
    require(type(obj) is dict and obj.keys() == fields, "wrong schema")
    data = obj[field]
    require(type(data) is list and data, "empty or malformed witness")
    if problem == 'ruler':
        integers(data, len(data), 10000)
        require(len(set(data)) == len(data), "duplicate mark")
        covered = 0
        for mark in data:
            covered |= 1 << mark
        diffs = 0
        for mark in data:
            diffs |= covered >> mark
        require(diffs == (1 << 10000) - 1, "missing differences")
    elif problem == 'scope':
        require([obj['n'], obj['k'], len(data)] == [7, 5, 7], "wrong dimensions")
        differences = set()
        for row in data:
            integers(row, 6)
            require(row[0] == 0 and all(x < y for x, y in zip(row, row[1:])), "unnormalized row")
            differences.update(y-x for x, y in combinations(row, 2))
        require(len(differences) == 105, "repeated difference")
        return max(row[-1] for row in data)
    elif problem in ('grid', 'sphere'):
        for point in data:
            integers(point, 2 if problem == 'grid' else 3, 64 if problem == 'grid' else 7)
        require(len(set(map(tuple, data))) == len(data), "duplicate point")
        if problem == 'grid':
            for a, b in data:
                distances = {(x-a)**2 + (y-b)**2 for x, y in data}
                require(len(distances) == len(data), "isosceles triple")
        else:
            require(len(data) <= 28 and all(determinant(s) for s in combinations(data, 5)),
                    "coplanar or cospherical quintuple")
    elif problem in ('area', 'disks'):
        count, dim = (12, 2) if problem == 'area' else (26, 3)
        require(len(data) == count, "wrong object count")
        for row in data:
            require(type(row) is list and len(row) == dim and
                    all(type(x) in (int, Fraction) and 0 <= x <= 1 for x in row),
                    "bad unit square coordinates")
        if problem == 'area':
            twice = min(abs((x-u)*(b-v)-(a-u)*(y-v))
                        for (u, v), (x, y), (a, b) in combinations(data, 3))
            require(twice >= Fraction(2, 10**9), "degenerate triangle")
            return Fraction(twice, 2)
        for x, y, r in data:
            require(0 < r <= min(x, 1-x, y, 1-y), "disk outside square")
        for (x, y, r), (a, b, s) in combinations(data, 2):
            require((x-a)**2 + (y-b)**2 >= (r+s)**2, "overlap")
        return sum(r for _, _, r in data)
    else:
        raise ValueError("unknown task")
    return len(data)
