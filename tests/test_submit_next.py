import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SubmitNext(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.run = self.base / "run"
        self.evidence = self.base / "verdict.json"
        self.verdict("partial")
        (self.base / "check.py").write_text(
            "from pathlib import Path\n"
            "import time\n"
            "if Path('busy').exists(): time.sleep(40)\n"
            "with Path('checks').open('a') as output: print('checked', file=output)\n"
            "print(Path('verdict.json').read_text())\n"
        )
        config = self.base / "config.json"
        # Under heavy load the two fresh interpreters can need over three
        # seconds to start. Keep the deliberate stall well above the deadline.
        config.write_text(json.dumps(dict(verifier=[sys.executable, "-IBS", "check.py"],
                                          evidence_files=[self.evidence.name], timeout=12)))
        self.cli("start", "Count the sample", "--run", self.run, "--steps", "3",
                 "--involvement", "consult", "--config", config)
        packet, _ = self.cli("next", self.run)
        self.reply = dict(request_id=packet["request_id"], strategy="count", claim="one", certificate=1)

    def verdict(self, status):
        self.evidence.write_text(json.dumps(dict(status=status, detail="Checked the sample.")))

    def cli(self, *args, reply=None, success=True):
        process = subprocess.run([sys.executable, ROOT / "xfactor.py", *map(str, args)],
                                 input=json.dumps(reply) if reply else None, capture_output=True,
                                 text=True, timeout=120)
        if success:
            self.assertEqual(process.returncode, 0, process.stderr)
            return json.loads(process.stdout), process.stderr
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(process.stdout, "")
        return process.stderr

    def advance(self, **kwargs):
        return self.cli("submit", self.run, "-", "--next", reply=self.reply, **kwargs)

    def test_equip_next_returns_the_request_without_invoking_a_configured_model(self):
        config = self.base / "model.json"
        config.write_text(json.dumps(dict(model=[sys.executable, "-c", "raise SystemExit(6)"])))
        packet, _ = self.cli("equip", self.run, "--config", config, "--next")
        self.assertEqual((packet["remaining"], packet["previous"]), (3, []))
        self.assertEqual(self.cli("next", self.run)[0], packet)
        self.assertEqual(self.cli("status", self.run)[0]["completed"], 0)

    def test_equip_next_uses_one_stable_request_and_preserves_a_checkpoint(self):
        config = self.base / "new.json"
        settings = json.loads((self.base / "config.json").read_bytes())
        config.write_text(json.dumps(dict(settings, verifier="check.py")))
        issue = self.cli("equip", self.run, "--config", config, "--next", success=False)
        self.assertIn("argv list", issue)
        self.assertEqual(self.cli("next", self.run)[0]["request_id"], self.reply["request_id"])
        config.write_text(json.dumps(dict(settings, verifier_scope="claim")))
        packet, _ = self.cli("equip", self.run, "--config", config, "--next")
        self.assertNotEqual(packet["request_id"], self.reply["request_id"])
        self.assertEqual(self.cli("equip", self.run, "--config", config, "--next"), (packet, ""))
        self.assertIn("stale", self.advance(success=False))
        self.reply["request_id"] = packet["request_id"]
        busy = self.base / "busy"
        busy.touch()
        self.assertIn("timed out", self.advance(success=False))
        config.write_text(json.dumps(dict(settings, verifier_scope="claim", knowledge="isolated")))
        recovered, _ = self.cli("equip", self.run, "--config", config, "--next")
        self.assertEqual(recovered["request_id"], self.reply["request_id"])
        self.assertEqual(recovered["previous"], [])
        self.assertEqual(json.loads((self.run / "state.json").read_bytes())["config"]["knowledge"], "isolated")
        busy.unlink()
        self.verdict("verified")
        next_packet, _ = self.cli("drive", self.run)
        self.assertEqual(next_packet["previous"][-1]["check"]["verifier_scope"], "claim")
        self.assertEqual(next_packet["remaining"], 2)
        self.assertEqual((self.base / "checks").read_text().splitlines(), ["checked"])

    def test_retry_after_timeout_returns_one_stable_packet(self):
        busy = self.base / "busy"
        busy.touch()
        self.assertIn("timed out", self.advance(success=False))
        self.assertTrue((self.run / "response.json").exists())
        busy.unlink()
        packet, _ = self.advance()
        self.assertNotEqual(packet["request_id"], self.reply["request_id"])
        self.assertEqual(packet["previous"][-1]["check"]["status"], "partial")
        self.assertEqual(self.advance(), (packet, ""))
        self.assertEqual(self.cli("next", self.run), (packet, ""))
        self.assertEqual((self.base / "checks").read_text().splitlines(), ["checked"])
        self.reply["claim"] = "different candidate"
        self.assertIn("differs from the committed", self.advance(success=False))

    def test_timeout_override_preserves_response_and_checker_identity(self):
        busy = self.base / "busy"
        busy.touch()
        self.assertIn("timed out", self.advance(success=False))
        state = json.loads((self.run / "state.json").read_bytes())
        self.assertEqual(json.loads((self.run / "response.json").read_bytes()), self.reply)
        busy.unlink()
        packet,_ = self.cli("drive", self.run, "--command-timeout", "24")
        self.assertEqual(packet["previous"][-1]["check"]["status"], "partial")
        updated = json.loads((self.run / "state.json").read_bytes())
        self.assertEqual(updated["history"][0]["response"], self.reply)
        self.assertEqual(updated["config"], dict(state["config"], timeout=24))
        self.assertEqual(state.get("configuration_history"), updated.get("configuration_history"))
        self.assertEqual(updated["steps"], state["steps"])
        self.assertEqual(updated["timeout_changes"][0]["request_id"], self.reply["request_id"])
        self.assertEqual(self.cli("drive", self.run, "--command-timeout", "24")[0], packet)
        self.assertEqual(json.loads((self.run / "state.json").read_bytes()), updated)
        self.assertEqual((self.base / "checks").read_text().splitlines(), ["checked"])

    def test_decision_and_expiry_on_replay(self):
        self.reply["decision"] = dict(question="Which sample should we count?", choices=[
            dict(id="first", label="First sample"), dict(id="last", label="Last sample")])
        waiting, _ = self.advance()
        self.assertEqual(waiting["status"], "awaiting_decision")
        self.assertEqual(self.cli("next", self.run), (waiting, ""))
        self.assertEqual(self.advance(), (waiting, ""))
        self.evidence.write_text(self.evidence.read_text() + "\n")
        packet, _ = self.advance()
        self.assertTrue(packet["previous"][-1]["check"]["needs_recheck"])
        self.assertEqual(self.cli("next", self.run), (packet, ""))

    def test_terminal_status_stale_evidence_and_recheck(self):
        self.verdict("verified")
        done, _ = self.advance()
        self.assertEqual((done["status"], done["completed"], done["objective"]), ("verified", 1, "Count the sample"))
        self.assertEqual(self.cli("next", self.run), (done, ""))
        self.assertEqual(self.advance(), (done, ""))
        self.verdict("partial")
        stale, _ = self.advance()
        self.assertEqual(stale["status"], "needs_recheck")
        self.assertEqual(self.cli("next", self.run), (stale, ""))
        self.cli("recheck", self.run)
        packet, _ = self.advance()
        self.assertEqual(packet["previous"][-1]["check"]["status"], "partial")
        self.assertEqual(self.cli("next", self.run), (packet, ""))
