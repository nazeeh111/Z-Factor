"""A project can find its saved runs without running a model or following directory links."""
import errno
import json
import os
import pty
import select
import shlex
from pathlib import Path
import subprocess
import tempfile
import unittest

RESEARCH = Path(__file__).resolve().parents[1] / "research"


class ProjectProgress(unittest.TestCase):
    def test_lists_recent_checkpoints_from_a_subdirectory(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            (project / ".git").mkdir()
            nested = project / "lab"
            nested.mkdir()
            def recent(*args):
                return json.loads(subprocess.check_output([str(RESEARCH), "--progress", *args], cwd=nested))

            self.assertEqual(recent()["runs"], [])
            directory = project / "research-runs"
            directory.mkdir()
            for number, name in enumerate(["first", "second", "interrupted"], 1):
                run = directory / name
                run.mkdir()
                checkpoint = run / "state.json"
                checkpoint.write_text(json.dumps({"objective": name, "status": "active", "steps": 4,
                                                  "history": [{}]}) if number < 3 else "{")
                os.utime(checkpoint, (number, number))
            (directory / "linked").symlink_to(directory / "first", target_is_directory=True)
            full = recent()
            self.assertEqual(full["total"], 3)
            self.assertEqual([r["recorded_status"] for r in full["runs"]], ["unreadable","active","active"])
            self.assertEqual(full["runs"][1]["objective"], "second")
            self.assertEqual(full["runs"][1]["completed_rounds"], 1)
            self.assertEqual(recent("--limit", "1")["runs"], full["runs"][:1])


    def test_terminal_progress_and_json_use_the_same_project(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp).resolve()
            (project / ".git").mkdir()

            def terminal(*args):
                master, slave = pty.openpty()
                # Drain the terminal while the command runs. A path repeated
                # in the help text can exceed the whole macOS tty buffer.
                with subprocess.Popen([str(RESEARCH), *args], cwd=project, stdin=subprocess.DEVNULL,
                                      stdout=slave) as child:
                    os.close(slave)
                    output = bytearray()
                    try:
                        while select.select([master], [], [], 120)[0]:
                            try:
                                chunk = os.read(master, 8192)
                            except OSError as error:
                                if error.errno != errno.EIO:
                                    raise
                                break
                            if not chunk:
                                break
                            output.extend(chunk)
                        self.assertEqual(child.wait(timeout=1), 0)
                    finally:
                        os.close(master)
                        if child.poll() is None:
                            child.kill()
                    return output.decode().replace("\r\n", "\n")

            self.assertIn("--setup", terminal())
            self.assertIn("--demo networks", terminal("--help"))
            self.assertIn("No saved investigations", terminal("--progress"))
            self.assertFalse((project / "research-runs").exists())
            run = project / "research-runs" / "O'Brien lab"
            run.mkdir(parents=True)
            (run / "state.json").write_text(json.dumps({"objective": "First\nline\x1b[31m",
                                                        "status": "active", "steps": 4, "history": [{}]}))
            listing = terminal("--progress")
            self.assertIn("1 of 4 rounds", listing)
            self.assertNotIn("\x1b", listing)
            self.assertEqual(shlex.split(listing.strip().splitlines()[-1]), [str(RESEARCH), "--progress", str(run)])
            row, = json.loads(terminal("--progress", "--json"))["runs"]
            self.assertEqual(row["objective"], "First\nline\x1b[31m")

    def test_invalid_working_notes_do_not_create_a_run(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp)
            for note in (["--context-file", "missing.txt"], ["--context", "  "]):
                with self.subTest(note=note):
                    result = subprocess.run([str(RESEARCH), "--run", "new run", *note], cwd=project,
                                            capture_output=True, text=True, timeout=120)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse((project / "new run").exists())
