"""Stage one trial from a frozen checkout and run the existing single-worker clock."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HARNESS = HERE.parent / 'search-decisions/harness'


def stage(desk, task, treatment, python, seconds):
    desk.mkdir(parents=True)
    shutil.copy2(HARNESS/'budget.py', desk)
    shutil.copy2(HERE/'lab', desk)
    (desk/'interpreter').write_text(str(python.absolute().parent))
    prompt = (HERE/'assignment.md').read_text()
    for key in ('problem', 'reference', 'direction', 'seconds'):
        value = dict(task, problem=task['task'], seconds=seconds)[key]
        prompt = prompt.replace(key.upper(), str(value))
    if treatment:
        for file in ('research', 'zfactor.py', 'xfactor.py', 'research_policy.py', 'CLI.md',
                     '.agents/skills/z-factor/SKILL.md', 'docs/discovery.md'):
            dest = desk/file
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT/file, dest)
        for name in ('integrations', 'catalog'):
            shutil.copytree(ROOT/name, desk/name, ignore=shutil.ignore_patterns('__pycache__'))
        prompt += ('\nUse Z Factor with your native tools. Here is the installed skill. '
                   'The Python helper is importable here and the field notes are in docs/discovery.md.\n\n'
                   + (desk/'.agents/skills/z-factor/SKILL.md').read_text())
    (desk/'TASK.md').write_text(prompt)


if __name__ == '__main__':
    tasks = json.loads((HERE/'tasks.json').read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('problem', choices=tasks)
    parser.add_argument('arm', choices=['native', 'z'])
    parser.add_argument('--python', type=Path, default=Path(sys.executable))
    args = parser.parse_args()
    desk = args.output/'desk'
    stage(desk, tasks[args.problem], args.arm == 'z', args.python, 300)
    print(f'Ready. Run ./lab start in {desk}', flush=True)
    while not (desk/'READY').exists():
        time.sleep(0.1)
    subprocess.run([sys.executable, HARNESS/'window.py', desk, args.output/'sealed', '--seconds', '300'], check=True)
