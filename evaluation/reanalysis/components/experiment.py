"""Prospective four-minute experiment. Each slot has the same code and access."""
import argparse
from pathlib import Path
from random import Random
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from collect import collect, export
from freeze import cases, CPU, freeze, read, stage
from scoring import require
from stage import digest, FAMILY, immutable, prepare, RELEASES, RULES, write
from integrity import validate_receipt
import standby

SECONDS = 240
ARMS = ("D", "DS", "R", "RS")
SKILL = "engine/.agents/skills/z-factor/SKILL.md"


def order():
    rng = Random(37129018)
    labels = list(cases())
    rng.shuffle(labels)
    result = []
    for wave, case in enumerate(labels, 1):
        methods = list(ARMS)
        rng.shuffle(methods)
        for arm in methods:
            key = digest(f"components/{len(result)}".encode())[:12]
            result.append(dict(id=key, wave=wave, case=case, arm=arm))
    return result


def plan():
    return dict(allocation=order(), methods=RELEASES, limits=dict(wall=SECONDS, cpu=CPU))


def build_desk(desk, prior, arm, alternative=None):
    require(arm in ARMS, "Unknown condition")
    prepare(desk, prior, "current")
    # Exactly the same runner for every slot. The engine directory is always present.
    lab = desk/"lab.py"
    code = lab.read_text()
    edits = {
        'if Path("engine").exists():': 'if read("engine/opening.json") == "retest":',
        "BUDGET = 720": f"BUDGET = {SECONDS}",
        ">= 100)[:6]": ">= 100)[:9]",
        "sorted(i for _, i in initial)": "sorted(i for _, i in initial[:6])+sorted(i for _, i in initial[6:])",
        '"public.py"]': '"engine/proposal.py"]',
        '"public.py", "--metric"': '"engine/proposal.py", "--metric"',
    }
    for before, after in edits.items():
        require(code.count(before) == 1, "Unrecognized original runner")
        code = code.replace(before, after)
    lab.write_text(code)
    (desk/"engine/proposal.py").write_bytes((HERE/"proposal.py").read_bytes())
    family = read(desk/"previous.json")["family"]
    (desk/"question.md").write_text((HERE/"question.md").read_text().format(definition=FAMILY[family]))
    write(desk/"engine/opening.json", "retest" if arm.startswith("R") else "direct")
    prompt = RULES.replace("720", str(SECONDS)).replace("The first observation is at 240 seconds. ", "")
    prompt += ("\n\nUse your usual research methods. The earlier measurement ledger is in run/. "
               "You may use the files and tools in engine/ as needed.\n")
    if arm.endswith("S"):
        prompt += "\n"+(desk/SKILL).read_text()
    (desk/"METHOD.md").write_text(prompt)
    return immutable(desk)


def observe(root, row, check, salt):
    # Charge the actual METHOD.md. No additional skill read is prescribed.
    route = "current" if row["arm"].startswith("R") else "native"
    result = collect(root, dict(row, arm=route), check, salt, budget=SECONDS, skill_in_prompt=True)
    validate_receipt(read(root/"lock.json")["cases"][row["case"]]["expected"], result, SECONDS)
    return result


def validate(lock):
    require(all(lock[k] == v for k, v in plan().items()), "Schedule, release or budget changed")
    require(set(lock["cases"]) == set(cases()), "Missing cases")
    previous = read(HERE.parent/"lock.json")
    require(lock["seed_commitment"] != previous["seed_commitment"], "Repeated seed")
    seen = {r["inputs"] for r in previous["cases"].values()}
    for label, pair in cases().items():
        case = lock["cases"][label]
        require((case["field"], case["edits"]) == pair, "Case changed")
        require(case["inputs"] not in seen, "Repeated input")
        seen.add(case["inputs"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("store", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--stage", action="store_true")
    mode.add_argument("--collect", type=Path)
    args = p.parse_args()
    root = args.store.resolve()
    if not args.stage and not args.collect:
        freeze(root, plan=plan(), followup=standby.reference)
    lock = read(root/"lock.json")
    validate(lock)
    if args.stage:
        stage(root, None, 1, len(cases()), schedule=order, build_desk=build_desk)
    if args.collect:
        require(lock == read(HERE/"lock.json"), "Lock differs from the public commitment")
        export(root, args.collect, schedule=order, extract=observe,
               followup=standby.reference, make_checker=standby.checker)
