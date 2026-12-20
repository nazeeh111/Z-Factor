"""Secondary inspection of the frozen comparison. Inputs stay masked throughout."""
from pathlib import Path
import sys
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analysis import analyze, decode, released
from freeze import cases, order
from integrity import validate_series


def diagnostic(lock, records):
    data = [dict(a, **decode(lock["cases"][a["case"]]["expected"], r))
            for a, r in zip(order(), records, strict=True)]
    rows = {}
    for count in (4, 12):
        selected = [r for r in data if cases()[r["case"]][1] == count]
        by_case = {(r["case"], r["repeat"], r["arm"]): r for r in selected}
        pairs = [(r, by_case[r["case"], r["repeat"], "native"]) for r in selected
                 if r["arm"] == "current"]
        pairs = [(z, n) for z, n in pairs if z["refreshed"] and n["refreshed"]]
        if not pairs:
            rows[str(count)] = dict(pairs=0)
            continue

        direct = mean(n["refresh_cpu"] for _, n in pairs)
        refresh = mean(z["refresh_cpu"] for z, _ in pairs)
        registration = mean(lock["cases"][z["case"]]["cold"]["cpu"] for z, _ in pairs)
        gap = refresh-direct
        rows[str(count)] = dict(pairs=len(pairs), direct=direct, selective=refresh, registration=registration,
                                warm=(gap/(18-count)), once=((gap+registration)/(18-count)))
    return rows


def display(summary, costs):
    print("| Workflow | Trials | 4 min | 12 min | Complete | Reconciled | Optimum | Closed |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    labels = {"native":"Native", "prior":"Previous release", "current":"Corrected release",
              "auto":"AutoResearch"}
    for arm, name in labels.items():
        r = summary["overall"][arm]
        print("|", name, "|", " | ".join(str(r[k]) for k in (
            "n", "early", "success", "complete", "reconciled", "optimum", "finished")), "|")
    print()
    print("| Workflow | Mean capped wait | Charged wall | Charged CPU | Wall per result | CPU per result |")
    print("|---|---:|---:|---:|---:|---:|")
    for arm, name in labels.items():
        r = summary["overall"][arm]
        print("|", name, "|", " | ".join(f"{r[k]:.2f}" if r[k] is not None else "—" for k in (
            "mean_wait", "wall", "cpu", "wall_per_result", "cpu_per_result")), "|")
    print()
    print("| Revised rows | Pairs | Direct | Selective | Registration | Warm threshold | Single-update threshold |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for count, item in costs.items():
        values = [f"{item[k]:.4f}" if item["pairs"] else "—"
                  for k in ("direct", "selective", "registration", "warm", "once")]
        print("|", count, "|", item["pairs"], "|", " | ".join(values), "|")


def resources(lock, records):
    """Descriptive follow-up. Preserve matching and average the two repeats per case."""
    from statistics import median
    rows = {(a["case"], a["repeat"], a["arm"]): decode(lock["cases"][a["case"]]["expected"], r)
            for a, r in zip(order(), records, strict=True)}
    print("\nPaired costs in seconds, corrected minus native")
    print("| Quantity | Lower | Tied | Higher | Mean difference | Median difference | Case min | Case max |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for key in ("first", "wall", "cpu", "refresh_cpu", "refresh_wall"):
        pairs = {c: [] for c in cases()}
        for c in cases():
            for i in (1, 2):
                a, b = (rows[c, i, arm][key] for arm in ("current", "native"))
                if a is not None and b is not None:
                    pairs[c].append(a-b)
        diffs = [v for values in pairs.values() for v in values]
        signed = [mean(values) for values in pairs.values() if len(values) == 2]
        if signed:
            print("|", key, "|", sum(x < 0 for x in diffs), "|", diffs.count(0), "|",
                  sum(x > 0 for x in diffs), "|", " | ".join(f"{v:.4f}" for v in
                  (mean(diffs), median(diffs), min(signed), max(signed))), "|")
    print("\nCold registration CPU and elapsed seconds",
          *(round(sum(r["cold"][k] for r in lock["cases"].values()), 4) for k in ("cpu", "wall")))
    print("Capped first-hit range", *(round(f(r["first"] for r in rows.values()), 3) for f in (min, max)))
    if all(r["success"] for r in rows.values()):
        print("Conditional upper bound on case discordance", round(1-.05**(1/len(cases())), 5))


def sensitivities(lock, records):
    """Exploratory changes to timing only. The registered grades stay fixed."""
    from scoring import grade
    from freeze import BUDGET
    import json
    starts = json.loads((Path(__file__).parent/"operations.json").read_bytes())["starts"]
    methods, paired = {}, {True: [], False: []}
    for a, r in zip(lock["allocation"], records, strict=True):
        expected = lock["cases"][a["case"]]["expected"]
        times = [f["elapsed"] for f in r["snapshots"] if r["events"]
                 and r["events"][f["events"]-1]["code"] == 0 and grade(expected, f)["success"]]
        key = a["case"], a["repeat"], a["arm"]
        methods[key] = starts[a["id"]], decode(expected, r)["first"], min(times, default=BUDGET)
    for case in cases():
        for repeat in (1, 2):
            z, n = [methods[case, repeat, arm] for arm in ("current", "native")]
            paired[z[0] < n[0]].append(z[1]-n[1])
    print("Corrected minus native first hit, by whether corrected opened first")
    for first, diffs in paired.items():
        print(first, len(diffs), round(mean(diffs), 3) if diffs else None)
    for arm in ("current", "native", "prior", "auto"):
        print("Mean capped first hit after exit 0", arm,
              round(mean(v[2] for k,v in methods.items() if k[2] == arm), 3))


def timing_curve(lock, records):
    """Post-run timing sensitivity at every whole minute through the original early cutoff."""
    from scoring import grade, require
    from freeze import EARLY

    times = {arm: [] for arm in ("native", "prior", "current", "auto")}
    for slot, record in zip(lock["allocation"], records, strict=True):
        target = lock["cases"][slot["case"]]["expected"]
        hit = None
        for frame in record["snapshots"]:
            passed = grade(target, frame)["success"]
            require(hit is None or passed, "First and latest scores diverge")
            if passed and hit is None:
                cpu = sum(e.get("cpu", 0) for e in record["events"][:frame["events"]])
                hit = (frame["elapsed"], cpu)
        require(hit is not None, "Recalculate the sensitivity with censoring")
        require(hit[0] == decode(target, record)["first"], "First success moved")
        times[slot["arm"]].append(hit)
    print("Post-run counts by elapsed minute, and mean CPU through the first verified save")
    for arm, hits in times.items():
        counts = [sum(s <= t for s, _ in hits) for t in range(60, EARLY+1, 60)]
        print(arm, *counts, round(mean(c for _, c in hits), 4))


if __name__ == "__main__":
    frozen = released()
    validate_series(*frozen)
    display(analyze(*frozen), diagnostic(*frozen))
    resources(*frozen)
    sensitivities(*frozen)
    timing_curve(*frozen)
