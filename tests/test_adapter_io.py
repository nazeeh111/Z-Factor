"""Bound storage without blocking adapters that write before reading stdin."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from integrations.adapter_io import exchange


class AdapterIO(unittest.TestCase):
    # Give both interpreters time to start on a busy host. The short deadline
    # test exercises timeouts separately from these transport assertions.
    COMMAND_TIMEOUT = 60

    def test_full_duplex_keeps_prefix_and_counts_complete_output(self):
        program = (
            "import sys\n"
            "sys.stdout.buffer.write(b'first' + b'x' * (2**20))\n"
            "sys.stdout.buffer.flush()\n"
            "data = sys.stdin.buffer.read()\n"
            "sys.stdout.buffer.write(data)\n"
        )
        payload = b"y" * (2**20 + 13)
        result, head, size = exchange([sys.executable, "-c", program], payload, cwd=Path.cwd(),
                                      env=None, timeout=self.COMMAND_TIMEOUT, limit=19)
        result.check_returncode()
        self.assertEqual(head, b"first" + b"x" * 14)
        self.assertEqual(size, 5 + 2**20 + len(payload))

    def test_adapter_that_ignores_input_returns_its_verdict(self):
        program = "import os; os.close(0); print('{}')"
        result, output, size = exchange([sys.executable, "-c", program], b"z" * 2**20, cwd=Path.cwd(),
                                        env=None, timeout=self.COMMAND_TIMEOUT, limit=20)
        self.assertEqual((result.returncode, json.loads(output), size), (0, {}, 3))

    def test_cancellation_before_launch_and_during_stdout_drain(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder) / "cancel"
            marker.touch()
            options = dict(cwd=folder, env=None, timeout=self.COMMAND_TIMEOUT, limit=8, cancel_marker=marker)
            # No process should start when a cancellation is already pending.
            self.assertIsNone(exchange(["./absent"], b"", **options))
            marker.unlink()
            program = ("import sys,time\n"
                       "open('cancel','w').close()\n"
                       "for _ in range(500):\n"
                       "    print('x'*1024,flush=True); time.sleep(.01)\n")
            self.assertIsNone(exchange([sys.executable, "-c", program], b"", **options))
            self.assertTrue(marker.exists())

    def test_timeout_remains_bounded_when_stdout_is_closed(self):
        with self.assertRaises(subprocess.TimeoutExpired):
            exchange([sys.executable, "-c", "import os,time; os.close(1); time.sleep(3)"], b"",
                     cwd=Path.cwd(), env=None, timeout=.15, limit=20)
