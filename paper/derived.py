"""Regenerate presentation data directly from the public precommitted scoring rule."""
from pathlib import Path
import json
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/"evaluation"/"reanalysis"
sys.path.insert(0, str(BASE))
from analysis import analyze, released
from integrity import validate_series
from freeze import order
from scoring import grade

LABELS = {"native": "Native", "current": "Corrected release",
          "prior": "Previous release", "auto": "AutoResearch"}


def trajectory(lock, measurements):
    lines = [r"\setlength{\unitlength}{1pt}", r"\begin{picture}(444,209)"]
    for panel, (arm, name) in enumerate(LABELS.items()):
        x, y = 23 + (panel%2)*224, 125-(panel//2)*102
        times = []
        for a, record in zip(order(), measurements, strict=True):
            if a["arm"] != arm:
                continue
            expected = lock["cases"][a["case"]]["expected"]
            hits = [s["elapsed"] for s in record["snapshots"] if grade(expected, s)["success"]]
            if hits:
                times.append(min(hits))
        def at(dx, dy, text):
            lines.append(r"\put(%.2f,%.2f){%s}" % (x+dx,y+dy,text))
        at(0, 77, r"\color{ink}\small\bfseries "+name)
        for n in (0,12,24):
            at(0, n*2.75, r"\color{rulegray}\linethickness{0.45pt}\line(1,0){180}")
            at(-5, n*2.75, r"\makebox(0,0)[r]{\footnotesize %d}"%n)
        for n in (0,60,120,180,240):
            at(n*.75, -10, r"\makebox(0,0){\footnotesize %d}"%n)
        for k in range(17):
            at(180, 4*k, r"\color{rust}\linethickness{0.65pt}\line(0,1){1.8}")
        stroke=r"\color{series}\linethickness{1.15pt}"
        step=0
        if len(times) != 24 or max(times) > 240:
            raise ValueError("Extend plot time range before rendering")
        for i, t in enumerate(sorted(times)+[240]):
            edge=round(t*.75,2)
            if edge>step:
                at(step, i*2.75, stroke+r"\line(1,0){%.2f}"%(edge-step))
            if i<len(times):
                at(edge, i*2.75, stroke+r"\line(0,1){2.75}")
            step=edge
    lines.append(r"\end{picture}")
    return "\n".join(lines)+"\n"


def row(*items):
    return " & ".join(map(str, items))+r" \\"+"\n"


def components():
    """Make the per-instance display contrasts and costs from the second protocol."""
    base = BASE/"components"
    sys.path.insert(0, str(base))
    from replay import summarize
    import gzip
    lock = json.loads((base/"lock.json").read_bytes())
    with gzip.open(base/"receipts.jsonl.gz") as data:
        evidence = [json.loads(line) for line in data]
    design = summarize(lock, evidence)
    if design != json.loads((base/"results.json").read_bytes()):
        raise ValueError("Published factorial result changed")
    cases, resources = [], []
    arms = ("D", "DS", "R", "RS")
    effects = design["contrasts"]["skill_case_s"]
    scale = max(1, max(map(abs, effects.values())))
    for i, (label, t) in enumerate(design["seconds"].items()):
        field, m, number = label.split("-")
        effect = effects[label]
        if i in (4, 8):
            cases.append("\\addlinespace[3pt]\n")
        left, width = min(0, 52*effect/scale), 52*abs(effect)/scale
        color = "series" if effect >= 0 else "rust"
        bar = (r"\begin{picture}(108,8)(-54,0)"
               r"\put(0,-3){\color{muted}\rule{.45pt}{13pt}}"
               r"\put(%.3f,1){\color{%s}\rule{%.3fpt}{5pt}}\end{picture}" %
               (left, color, width))
        cases.append(row(f"{field.capitalize()} {m}/{number}", *(f"{t[a]:.1f}" for a in arms),
                         "$%+.1f$" % effect if effect else "0", bar))
    for a in arms:
        v = design["conditions"][a]
        per_hit = "---" if v["wall_per_result"] is None else f'{v["wall_per_result"]:.1f}'
        resources.append(row(a, v["hit"], v["success"], v["complete"], v["finished"], v["errors"],
                             f'{v["mean_wait"]:.1f}', f'{v["cpu"]:.1f}', per_hit))
    return {"CaseRows": cases, "ComponentRows": resources}


def tables(lock, evidence):
    validate_series(lock, evidence)
    summary = analyze(lock, evidence)
    totals = summary["overall"]
    costs, examples, refresh = [], [], []
    for arm, label in LABELS.items():
        v = totals[arm]
        costs.append(row(label, *(f"{v[key]:,.2f}" for key in
                         ("mean_wait", "wall", "cpu", "wall_per_result", "cpu_per_result"))))
    for line in (BASE/"components/examples.jsonl").read_bytes().splitlines():
        ex = json.loads(line)
        a = ex["answer"]
        examples.append(row(ex["field"].capitalize(), ex["edits"], f'{ex["unrestricted"]:,}',
                            f'{a["best"]:,}', f'{a["ties"]:,}'))
    log = [json.loads(line) for line in (BASE/"refresh/timings.jsonl").read_bytes().splitlines()]
    for n in (1, 4):
        medians = []
        for arm in ("direct", "cache", "select", "all"):
            times = [r["cpu"] for r in log[3:] if len(r["changed"]) == n and r["arm"] == arm and r["ok"]]
            if len(times) != 4:
                raise ValueError("Missing comparison")
            medians.append(f"{median(times):.3f}")
        refresh.append(row(f"{n} of 6", *medians))
    values = {"PublicRows": examples, "CostRows": costs, "RefreshRows": refresh}
    values.update(components())
    tables = "".join("\\newcommand{\\"+key+"}{%\n"+"".join(value)+"}\n" for key, value in values.items())
    return {"tables.tex": tables, "trajectory.tex": trajectory(lock, evidence)}


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for file, data in tables(*released()).items():
        target = HERE/file
        if args.write:
            target.write_text(data)
        elif not target.is_file() or target.read_text() != data:
            raise SystemExit("Regenerate " + file)
        print(file, "matched" if not args.write else "written")
