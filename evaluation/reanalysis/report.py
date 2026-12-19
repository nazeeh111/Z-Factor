"""Secondary inspection of the frozen comparison. Inputs stay masked throughout."""
from pathlib import Path
import sys
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analysis import analyze, decode, released
from freeze import cases, order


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


if __name__ == "__main__":
    frozen = released()
    display(analyze(*frozen), diagnostic(*frozen))
