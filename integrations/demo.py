"""Replay a search over 103 real concrete mixtures offline."""
import argparse
import csv
import json
from pathlib import Path
import sys

from zfactor import suggest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "mixtures"


def replay(designs, actual, batches=4, exploration=None, *, curves=False):
    """Expose outcomes to the planner only after each whole batch is chosen."""
    seen, history = {}, []

    def observe(ids, **details):
        seen.update({k: actual[k] for k in ids})
        winner = max(seen, key=seen.get)
        history.append(dict(ids=ids, measured=len(seen), best_id=winner,
                            best_score=seen[winner], **details))

    observe(list(designs)[:6])
    for i in range(batches):
        plan = suggest(designs, seen, batch=4, remaining=16-4*i, exploration=exploration)
        details = dict(picks=plan.picks, exploration=plan.exploration, available=plan.available)
        if curves:
            details["forecasts"] = sorted(
                (plan.predict(x) for k, x in designs.items() if k not in seen), reverse=True)
        observe(plan.ids, **details)
    return seen, history


def walkthrough(header, rows, designs, actual):
    data = {}
    for method, weight in [("budget", None), ("fixed", 1.6), ("greedy", 0.)]:
        seen, history = replay(designs, actual, exploration=weight, curves=True)
        data[method] = dict(history=history, readings=seen)
    payload = dict(runs=data, header=header, designs=[row[:-1] for row in rows])
    template = (EXAMPLE / "replay.html").read_text(encoding="utf-8")
    encoded = json.dumps(payload, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    return template.replace("<!-- replay data -->", encoded)


def main(argv, launcher="./research"):
    again = f"{launcher} --demo --table 0 | {launcher} --suggest - --batch 4 --remaining 16"
    parser = argparse.ArgumentParser(prog=launcher + " --demo", description=__doc__,
                                     epilog=f"Rebuild the first batch with {again}. For graph theory, try {launcher} --demo networks.")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Emit the batch history as JSON")
    output.add_argument("--table", type=int, choices=range(5), metavar="N",
                        help="Emit only measurements known after N batches (0 to 4) as CSV")
    output.add_argument("--html", action="store_true", help="Print a self-contained interactive replay")
    parser.add_argument("--exploration", type=float, help="Compare a fixed novelty weight (0 for greedy)")
    args = parser.parse_args(argv)
    with (EXAMPLE / "measurements.csv").open(newline="", encoding="utf-8") as stream:
        header, *rows = csv.reader(stream)
    designs = {k: list(map(float, features)) for k, *features, _ in rows}
    actual = {k: float(value) for k, *_, value in rows}
    if args.html:
        if args.exploration is not None:
            parser.error("The interactive replay includes three preset policies. Omit --exploration.")
        print(walkthrough(header, rows, designs, actual))
        return
    seen, history = replay(designs, actual, 4 if args.table is None else args.table, args.exploration)
    if args.table is not None:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(header)
        for row in rows:
            writer.writerow(row if row[0] in seen else [*row[:-1], ""])
        return
    full = max(actual, key=actual.get)
    if args.json:
        print(json.dumps(dict(source="UCI Concrete Slump Test", unit="MPa",
                              history=history, catalog_best=dict(id=full, score=actual[full])), indent=2))
        return
    print("Z-Factor   /   UCI Concrete Slump Test")
    print("Find high 28-day strength in 103 existing measurements. No new tests are run.\n")
    print("Round    Revealed                      Seen     Best so far")
    for i, row in enumerate(history):
        print(f"{i or 'Seed'!s:<9}{' '.join(row['ids']):<30}{row['measured']:>4}     "
              f"{row['best_id']}   {row['best_score']:.2f} MPa")
    print(f"\nFull catalog maximum   {full}   {actual[full]:.2f} MPa")
    for i, row in enumerate(history[1:], 1):
        for pick in row["picks"]:
            if pick["id"] == full:
                print(f"Before round {i}, {full} ranked {pick['prediction_rank']} of "
                      f"{row['available']} by predicted strength ({pick['prediction']:.2f} MPa).")
    print("\nReplay the first choice")
    if args.exploration is not None:
        again += f" --exploration {args.exploration:g}"
    print("  " + again)
