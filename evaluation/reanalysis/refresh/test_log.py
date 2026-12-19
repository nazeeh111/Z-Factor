"""A failed command still needs a row. Recorded success requires both exit and evidence."""
import io
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compare import trial, summary
from scoring import require


def controls():
    expected = [1]*6
    for code, output in ((0,b"not JSON"), (0,b"[]"), (0,b'{"answers":[1,1,1,1,1,1]}'),
                         (0,b'{"checked":[],"answers":[2,1,1,1,1,1]}'), (9,b"")):
        stream = io.StringIO()
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], code, output, b"")):
            _, ok = trial(HERE, "register", expected, [], stream, 0)
        log = json.loads(stream.getvalue())
        require(not ok and not log["ok"] and log["code"] == code, "Unreported worker failure")
    for mutation in ("missing", "code", "unchanged", "setup"):
        data = [json.loads(line) for line in (HERE/"timings.jsonl").read_bytes().splitlines()]
        if mutation == "missing":
            del data[3]["ok"]
        elif mutation == "code":
            data[3]["code"] = 91
        elif mutation == "unchanged":
            for row in data[3:7]:
                row["target"] = data[1]["target"]
        else:
            data[1] = {}
        try:
            summary(data)
        except ValueError:
            continue
        raise ValueError("Accepted changed cost evidence")
    print("Five unsuccessful commands retained and four invalid logs rejected")


if __name__ == "__main__":
    controls()
