"""Exercise all four openings on one public, unscored instance."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiment import ARMS, build_desk, CPU, observe, order, read, SECONDS, SKILL, write
from cases import example
from scoring import grade, masked, require
from standby import checker, reference
import json
from stage import build, immutable


def run(root):
    old, new = example("optics", 4)
    prior = root/"previous"
    build(prior, "optics", old, new)
    answer, _ = reference("optics", new, read(prior/"previous.json")["witness"])
    check = checker("optics", new)
    salt = b"public-test"
    shared, prompts = [], {}
    for arm in ARMS:
        desk = root/"desks"/arm
        files = build_desk(desk, prior, arm)
        write(root/(arm+".desk"), dict(files=files, setup_cpu=0, setup_wall=0))
        write(root/"lock.json", dict(cases=dict(example=dict(expected=masked(salt, answer)))))
        prompts[arm] = (desk/"METHOD.md").read_text()
        cmd = [sys.executable, "-BS", "lab.py"]
        started = subprocess.check_output(cmd+["start"], cwd=desk)
        expected = arm.endswith("S")
        require(((desk/SKILL).read_bytes() in started) == expected, "Incorrect skill display")
        require(prompts[arm].encode() in started, "Prompt changed")
        clock = read(desk/"clock.json")
        require((clock["budget"], clock["cpu"]) == (SECONDS, CPU), "Wrong budget")
        shared.append((read(desk/"answer.json"), read(desk/"limits.json"),
                       {k:v for k,v in files.items() if k not in ("METHOD.md", "engine/opening.json")}))
        write(desk/"answer.json", answer)
        result = json.loads(subprocess.check_output(cmd+["check"], cwd=desk))
        require((result["metric"], result["achieved"]) == (answer["best"], answer["payoffs"]),
                "Public witness check changed")
        subprocess.run(cmd+["finish"], cwd=desk, check=True)
        r = observe(root, dict(id=arm, arm=arm, case="example"), check, salt)
        truth = masked(salt, answer)
        require(r["closed"] is not None and r["refreshed"], "Incorrect measurement route")
        require(not grade(truth, r["snapshots"][0])["success"], "Initial design got credit")
        require(grade(truth, r["snapshots"][-1])["complete"], "Correct result lost")
        require(immutable(desk) == files, "Supplied files changed")
    require(prompts["D"] == prompts["R"] and prompts["DS"] == prompts["RS"], "Prompts differ")
    require(all(x == shared[0] for x in shared), "Different data or supplied code")
    slots = order()
    require(len({r["id"] for r in slots}) == len(slots) == 48, "Invalid roster")
    print("Matched four opening views, display, charges, assigned rechecks and answers")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        run(Path(tmp).resolve())
