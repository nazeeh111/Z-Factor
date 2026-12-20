"""Recheck the reviewed finite implications. The graph reductions remain assumptions."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parent
PINS = {
    "square.md": "799477a702dd7d5b0bd1c21a588accfdf1dd541fefa8b262f45c11e30a7c5695",
    "pent.md": "3b6cd5221e809bb017dd5d17f280dcc0fbd6816873137e1eb64e2f5c283aa6f1",
    "objective.txt": "c8e6bf37470e5f9f49d7a1e61ab95338545b472b1cf3b681a8cf10e4b57536fd",
    "adversary/REVIEW.md": "4c8b63f1cb70bc4b0e6af18d2b41392bb5aa1f6acc1922767f18ac0fbd0a9686",
    "adversary/check.py": "a8dbfb3da661880b1f3d5c4096f8fd7103f8e5255ccda5ec90588c2133803911",
}
MODEL = "A simple undirected graph on 48 vertices has maximum degree four and diameter at most three."
REDUCTION = "The walk count and the matching reduction in square.md hold."
LAYERS = "The layer count and necessary incidences in pent.md hold."
DETAIL = "The independent finite check passed. The reductions use the reviewed proof."
CLAIMS = {"square": "The graph has no triangles or squares.",
          "pentagon": "The graph has girth six and every vertex is on a six-cycle."}


def verify(packet):
    reply = packet["response"]
    group = reply.get("certificate", {}).get("evidence_group")
    if (packet["objective"] != (ROOT/"objective.txt").read_text() or group not in CLAIMS
            or reply.get("claim") != CLAIMS[group]):
        return dict(status="unresolved", detail="Different statement or objective.")
    assumptions = [MODEL, REDUCTION]
    if group == "pentagon":
        expected = {"1": dict(status="conditional", verified_claim=CLAIMS["square"],
                              assumptions=assumptions, detail=DETAIL)}
        if packet.get("premises") != expected:
            return dict(status="unresolved", detail="Missing or changed square exclusion.")
        assumptions = assumptions + [LAYERS]
    elif packet.get("premises"):
        return dict(status="unresolved", detail="Unexpected premise.")
    unused = "pent.md" if group == "square" else "square.md"
    for path, expected in PINS.items():
        if path != unused and sha256((ROOT/path).read_bytes()).hexdigest() != expected:
            return dict(status="unresolved", detail="Review needed for " + path)
    with redirect_stdout(sys.stderr):
        runpy.run_path(str(ROOT/"adversary/check.py"))[group]()
    return dict(status="conditional", verified_claim=CLAIMS[group], assumptions=assumptions, detail=DETAIL)


if __name__ == "__main__":
    print(json.dumps(verify(json.load(sys.stdin))))
