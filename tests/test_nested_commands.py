import fcntl
import os
import signal
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from integrations import adapter_io, paper


class WorkerClock:
    """Expire the real adapter once a descendant actually owns its lock."""
    sleep = staticmethod(time.sleep)

    def __init__(self, path):
        self.path = Path(path)

    def monotonic(self):
        now = time.monotonic()
        # Use a real upper bound too, so failed launches cannot hang this test.
        return now + (600 if self.path.exists() and self.path.read_bytes() == b"ready" else 0)


class NestedCommands(unittest.TestCase):
    DEADLINE = 60
    LEASE = 180

    def test_group_probe_waits_through_permission_error_but_stays_bounded(self):
        with mock.patch.object(adapter_io.os, "killpg") as probe, mock.patch.object(adapter_io, "time") as clock:
            probe.side_effect = [PermissionError, None, ProcessLookupError]
            clock.monotonic.side_effect = [0, 0, .01, .02]
            adapter_io.wait_for_group_exit(17)
            self.assertEqual(probe.call_args_list, [mock.call(17, 0)] * 3)
            probe.reset_mock()
            probe.side_effect = PermissionError
            clock.monotonic.side_effect = [0, 0, 1]
            adapter_io.wait_for_group_exit(17)
            probe.assert_called_once_with(17, 0)

    def test_outer_deadline_stops_a_worker_of_a_nested_verifier(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "worker.py").write_text(
                "import fcntl,time\n"
                "with open('held', 'w') as f:\n"
                f" fcntl.flock(f, fcntl.LOCK_EX); f.write('ready'); f.flush(); time.sleep({self.LEASE})\n")
            (root / "nested.py").write_text(
                "import sys\n"
                "from integrations import adapter_io\n"
                "adapter_io.exchange([sys.executable, 'worker.py'], b'', cwd='.', env=None, timeout=120, limit=100)\n")
            env = dict(os.environ, PYTHONPATH=str(Path(adapter_io.__file__).resolve().parents[1]))
            with (mock.patch.object(adapter_io, "time", WorkerClock(root / "held")),
                  self.assertRaises(subprocess.TimeoutExpired)):
                adapter_io.exchange([sys.executable, "nested.py"], b"", cwd=folder, env=env, timeout=self.DEADLINE, limit=100)
            with (root / "held").open() as lease:
                self.assertEqual(lease.read(), "ready")
                for _ in range(20):
                    try:
                        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except BlockingIOError:
                        time.sleep(.02)
                else:
                    self.fail("a nested verifier worker retained its lock past the parent deadline")

    def test_nested_deadline_stops_descendants_before_the_caller_continues(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "child.py").write_text(
                "import subprocess,sys,time\n"
                "subprocess.Popen([sys.executable, '-c', \"import fcntl,time; f=open('held','w'); "
                f"fcntl.flock(f,fcntl.LOCK_EX); f.write('ready'); f.flush(); time.sleep({self.LEASE})\"])\n"
                f"time.sleep({self.LEASE})\n")
            (root / "batch.py").write_text(
                "import fcntl,subprocess,sys\nfrom integrations import adapter_io\n"
                "from test_nested_commands import WorkerClock\n"
                "adapter_io.time = WorkerClock('held')\n"
                f"try: adapter_io.exchange([sys.executable,'child.py'], b'', cwd='.', env=None, timeout={self.DEADLINE}, limit=100)\n"
                "except subprocess.TimeoutExpired: pass\n"
                "with open('held') as f:\n assert f.read()=='ready'; fcntl.flock(f,fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
                "print('batch continued')\n")
            env = dict(os.environ, PYTHONPATH=os.pathsep.join(
                (str(Path(__file__).resolve().parent), str(Path(adapter_io.__file__).resolve().parents[1]))))
            result, output, _ = adapter_io.exchange([sys.executable, "batch.py"], b"", cwd=folder, env=env,
                                                    timeout=120, limit=150)
            self.assertEqual((result.returncode, output.strip()), (0, b"batch continued"))

    def test_ctrl_c_during_popen_releases_the_spawned_worker(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            real_popen = subprocess.Popen

            def interrupt_launch(*args, **kwargs):
                proc = real_popen(*args, **kwargs)
                end = time.monotonic() + self.DEADLINE
                while time.monotonic() < end:
                    if (root / "ready").exists():
                        break
                    time.sleep(.005)
                signal.raise_signal(signal.SIGINT)
                return proc

            worker = ("import fcntl,time; from pathlib import Path; f=open('lease','w'); "
                      f"fcntl.flock(f,fcntl.LOCK_EX); Path('ready').touch(); time.sleep({self.LEASE})")
            with mock.patch.object(adapter_io.subprocess, "Popen", side_effect=interrupt_launch):
                with self.assertRaises(KeyboardInterrupt):
                    adapter_io.exchange([sys.executable, "-c", worker], b"", cwd=folder, env=None,
                                        timeout=self.DEADLINE, limit=20)
            self.assertTrue((root / "ready").exists())
            with (root / "lease").open() as lease:
                fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_guardian_preserves_command_launch_errors_and_exit_status(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "missing-command"
            with self.assertRaises(FileNotFoundError) as caught:
                adapter_io.exchange([str(missing)], b"", cwd=folder, env=None, timeout=self.DEADLINE, limit=20)
            self.assertEqual(caught.exception.filename, str(missing))

            for status in (75, -signal.SIGINT, -signal.SIGTERM, -signal.SIGPIPE):
                with self.subTest(status=status):
                    program = (f"raise SystemExit({status})" if status > 0 else
                               f"import os,signal; signal.signal({-status}, signal.SIG_DFL); "
                               f"os.kill(os.getpid(), {-status})")
                    argv = [sys.executable, "-c", program]
                    result, _, _ = adapter_io.exchange(argv, b"", cwd=folder, env=None, timeout=self.DEADLINE, limit=20)
                    self.assertEqual((result.args, result.returncode), (argv, status))

    def test_paper_compiler_exit_releases_its_worker_without_waiting_for_inherited_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "compile.py").write_text(
                "import subprocess,sys,time\nfrom pathlib import Path\n"
                "subprocess.Popen([sys.executable, '-c', \"import fcntl,time; from pathlib import Path; "
                "f=open('lease','w'); fcntl.flock(f,fcntl.LOCK_EX); Path('ready').touch(); "
                "time.sleep(30); Path('unexpected').touch()\"])\n"
                "while not Path('ready').exists(): time.sleep(.01)\n"
                "print('compiler detail', file=sys.stderr, flush=True)\n")
            self.assertIn("compiler detail", paper.execute([sys.executable, "compile.py"], root, os.environ))
            # A surviving worker would either own the lease or have completed its delayed write.
            with (root / "lease").open() as lease:
                fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertFalse((root / "unexpected").exists())
