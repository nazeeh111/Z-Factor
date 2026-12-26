import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
CORE = [sys.executable, str(ROOT / "xfactor.py")]


class Continuity(unittest.TestCase):
    def test_kill_after_model_commit_and_drift_after_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            run = base / "run"
            model = base / "model.py"
            model.write_text(
                "import json, sys\nfrom pathlib import Path\n"
                "request = json.load(sys.stdin)\n"
                "with Path('calls').open('a') as out: print(request['request_id'], file=out)\n"
                "print(json.dumps(dict(request_id=request['request_id'], strategy='count', "
                "claim='two', certificate=2)))\n"
            )
            check = base / "checker.py"
            check.write_text(
                "import fcntl, json, sys, time\nfrom pathlib import Path\n"
                "p = json.load(sys.stdin)\n"
                "if not Path('checking').exists():\n"
                "    with Path('checker.lock').open('w') as held:\n"
                "        fcntl.flock(held, fcntl.LOCK_EX)\n"
                "        Path('checking').touch()\n"
                "        deadline = time.monotonic() + 8\n"
                "        while not Path('release-checker').exists() and time.monotonic() < deadline:\n"
                "            time.sleep(.01)\n"
                "        Path('old-checker-still-running').touch()\n"
                "        sys.exit(1)\n"
                "ok = p['objective'] == 'Count the lines in input.txt' and "
                "len(Path('input.txt').read_text().splitlines()) == p['response']['certificate']\n"
                "print(json.dumps(dict(status='verified' if ok else 'unresolved', detail='line count')))\n"
            )
            data = base / "input.txt"
            data.write_text("first\nsecond\n")
            config = base / "config.json"
            config.write_text(json.dumps({"model": [sys.executable, model.name],
                                         "verifier": [sys.executable, check.name],
                                         "evidence_files": [check.name, data.name]}))
            def cli(*args):
                return json.loads(subprocess.check_output([*CORE, *map(str, args)]))

            cli("start", "Count the lines in input.txt", "--run", run, "--config", config, "--steps", "1")
            process = subprocess.Popen([*CORE, "drive", str(run)], start_new_session=True)
            try:
                # Interpreter startup can dominate on a busy host. Once the
                # checker is ready the separate two-second cleanup bound applies.
                ready = base / "checking"
                deadline = time.monotonic() + 60
                while not ready.exists():
                    self.assertIsNone(process.poll(), "Driver exited before its checker was ready")
                    self.assertLess(time.monotonic(), deadline, "Checker did not start within 60 seconds")
                    time.sleep(.025)
                self.assertTrue((run / "response.json").is_file())
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
            data.unlink()
            try:
                with (base / "checker.lock").open() as lease:
                    deadline = time.monotonic() + 2
                    while True:
                        try:
                            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            break
                        except BlockingIOError:
                            self.assertLess(time.monotonic(), deadline,
                                            "The killed driver left its verifier running")
                            time.sleep(.02)
                self.assertFalse((base / "old-checker-still-running").exists())
            finally:
                (base / "release-checker").touch()
            data.write_text("first\nsecond\n")
            self.assertEqual(cli("drive", run)["status"], "verified")
            self.assertEqual(cli("status", run)["completed"], 1)
            self.assertEqual(len((base / "calls").read_text().splitlines()), 1)
            data.write_text("first\nsecond\nthird\n")
            self.assertEqual(cli("status", run)["status"], "needs_recheck")
            self.assertEqual(cli("recheck", run)["status"], "unresolved")
            self.assertEqual(cli("status", run)["status"], "exhausted")
            self.assertEqual(len((base / "calls").read_text().splitlines()), 1)
