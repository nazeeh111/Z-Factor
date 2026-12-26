"""A result available before launch has the same integrity and cost rules as a submission."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from xfactor import parse
from test_research_policy import assessment

ROOT = Path(__file__).resolve().parents[1]
QUESTION = "Is the supplied value seven?\n"


class Record(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.run = self.d / "run"
        self.path = self.run / "state.json"
        (self.d/"question").write_text(QUESTION)
        (self.d/"reading").write_text("7")
        (self.d/"verify.py").write_text(
            'import json,sys\nfrom pathlib import Path\np=json.load(sys.stdin)\n'
            'if Path("busy").exists(): sys.exit(75)\n'
            'c=p["response"]["certificate"]\n'
            'ok=p["objective"]==Path("question").read_text() and type(c)==int and c==7==int(Path("reading").read_text())\n'
            'print(json.dumps(dict(status="verified" if ok else "unresolved", detail="Read registered value.", '
            'verified_claim="The value is seven." if ok else None)))\n')
        self.cfg = dict(verifier=[sys.executable,"-B","-S","verify.py"],evidence_files=["verify.py","reading","question"],
                        live_research=True,memory=False)
        self.entry = dict(strategy="Read the measurement.",claim="The value may be 7.",certificate=7,
                          research_check=dict(local_calculation="No inference beyond the supplied file."))

    def call(self,*args,entry=None,ok=True):
        r = subprocess.run([sys.executable,"-B","-S",str(ROOT/"research"),*args],capture_output=True,
                           cwd=self.d,text=True,timeout=120,input=json.dumps(entry))
        self.assertEqual(ok,r.returncode==0,r.stderr+r.stdout[:100])
        return json.loads(r.stdout) if ok else r.stderr

    def record(self, *, ok=True):
        (self.d/"cfg.json").write_text(json.dumps(self.cfg))
        return self.call("--record","-","--run","run","--goal-file","question","--steps","2",
                         "--involvement","autonomous","--config","cfg.json",entry=self.entry,ok=ok)

    def test_ready_result_still_requires_the_checker_and_reacts_to_drift(self):
        self.cfg["reuse_verified"] = True
        self.assertEqual(self.record()["status"],"verified")
        original = self.path.read_bytes()
        self.assertIn("already exists",self.record(ok=False))
        self.assertEqual(self.path.read_bytes(),original)
        trace=self.call("--trace","run")
        self.assertEqual((len(trace["findings"]),trace["remaining"]),(1,1))
        self.assertEqual(trace["objective"],QUESTION)
        (self.d/"reading").write_text("5")
        self.assertEqual(self.call("--trace","run")["findings"][0]["state"],"stale")
        self.assertEqual(self.call("--retest","run")["rechecked"],[1])
        self.assertEqual(self.call("--resume","run")["remaining"],1)

    def test_invalid_reply_never_binds_an_id_or_runs_a_capability(self):
        saved = self.entry.copy()
        for change in (dict(request_id="old"),dict(tool_call={"name":"ignored"}),dict(objective=QUESTION.strip()),
                       dict(claim=""),dict(certificate=None),dict(depends_on=[1]),dict(research_check=None)):
            self.entry = dict(saved,**change)
            self.record(ok=False)
            self.assertFalse(self.path.exists())
        self.entry = saved
        self.cfg["model"] = [sys.executable,"-c","raise ValueError()"]
        self.assertIn("without a model",self.record(ok=False))
        self.assertFalse(self.path.exists())

    def test_file_input_without_verifier_is_unresolved(self):
        (self.d/"answer.json").write_text(json.dumps(self.entry))
        result=self.call("--record","answer.json","--run","run","--goal-file","question")
        self.assertEqual(result["latest"]["status"],"unresolved")
        self.assertNotIn("research_checkpoint",result["latest"])
        self.assertEqual(result["completed"],1)
        self.assertEqual(self.call("--trace","run")["findings"][0]["state"],"unregistered")
        self.call("--resume","run","--record","answer.json",ok=False)

    def test_failed_check_resumes_once_without_reading_the_input_file_again(self):
        (self.d/"busy").touch()
        self.record(ok=False)
        before=json.loads(self.path.read_bytes())
        self.assertEqual(before["recording"]["certificate"], 7)
        self.call("--retest","run",ok=False)
        self.assertEqual(len(before["history"]),0)
        (self.d/"busy").unlink()
        self.assertEqual(self.call("--resume","run")["status"],"verified")
        result=json.loads(self.path.read_bytes())
        self.assertEqual(len(result["history"]),1)
        self.assertEqual(result["history"][0]["response"]["request_id"],before["pending"]["request_id"])
        self.assertNotIn("recording",result)
        self.assertFalse((self.run/"response.json").exists())

    def test_record_timeout_names_the_durable_answer_and_recovers_without_input(self):
        self.cfg["timeout"] = .01
        error = self.record(ok=False)
        self.assertIn("timed out", error)
        self.assertIn("--progress", error)
        self.assertIn("--resume", error)
        self.assertIn("--command-timeout", error)
        self.assertIn(str(self.run.resolve()), error)
        before = json.loads(self.path.read_bytes())
        self.assertEqual(before["recording"]["certificate"], 7)
        self.assertFalse(before["history"])
        self.call("--progress", "run")
        self.assertEqual(self.call("--resume", "run", "--command-timeout", "60")["status"], "verified")
        self.call("--resume", "run")
        after = json.loads(self.path.read_bytes())
        self.assertEqual([item["response"] for item in after["history"]], [before["recording"]])

    def test_interrupted_initial_save_cannot_change_result_or_invoke_established_tool(self):
        # Inject Ctrl-C *after* the real atomic update has been flushed.
        hook = """
import sys,runpy
sys.path.insert(0, sys.argv[1])
import xfactor
original = xfactor.save
def interrupt(path,*args,**kwargs):
    original(path,*args,**kwargs)
    if path.name == 'state.json':
        raise KeyboardInterrupt
xfactor.save = interrupt
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        self.cfg["capabilities"] = {"extra":{"argv":[sys.executable,"-c","open('BYPASS','w').close()"],
                                              "description":"Sentinel"}}
        self.cfg["established"] = {"strategy":"Other","claim":"Try a tool",
                                    "tool_call":{"name":"extra","input":{}}}
        for name,cfg in [("tool",self.cfg),("plain",dict(memory=False,live_research=True))]:
            (self.d/"cfg.json").write_text(json.dumps(cfg))
            args = [sys.executable,"-B","-S","-c",hook,str(ROOT),str(ROOT/"research"),"--record","-",
                    "--run",name,"--goal-file","question","--steps","1","--config","cfg.json"]
            p = subprocess.run(args,cwd=self.d,capture_output=True,text=True,timeout=120,input=json.dumps(self.entry))
            self.assertEqual(p.returncode,130,p.stderr)
            saved = self.d/name/"state.json"
            before = json.loads(saved.read_bytes())
            self.assertEqual(before["recording"]["certificate"],7)
            self.assertEqual(before["recording"]["request_id"],before["pending"]["request_id"])
            self.call("--resume",name)
            after = json.loads(saved.read_bytes())
            self.assertFalse((self.d/"BYPASS").exists())
            self.assertNotIn("recording",after)
            row, = after["history"]
            self.assertEqual(row["origin"],"recorded result")
            self.assertEqual(row["response"]["certificate"],7)
            self.assertNotIn("research_checkpoint",row["check"])
            self.assertEqual(len(self.call("--trace",name)["findings"]),1)

    def test_verdict_without_bindings_is_historical_and_can_be_explicitly_rechecked(self):
        del self.cfg["evidence_files"]
        self.entry["research_check"] = assessment()
        self.assertEqual(self.record()["evidence_status"],"unregistered")
        self.assertIn("No registered inputs",self.call("--progress","run")["evidence_warning"])
        trace = self.call("--trace","run")
        self.assertEqual(trace["source_assessments"][0]["sources"],self.entry["research_check"]["sources"])
        self.assertEqual(trace["source_assessments"][0]["attempt"],1)
        (self.d/"reading").write_text("5")
        self.assertEqual(self.call("--retest","run")["rechecked"],[])
        receipt = self.call("--retest","run","--all")
        self.assertEqual(receipt["rechecked"],[1])
        self.assertEqual(receipt["findings"][0]["status"],"unresolved")

    def test_catalog_uses_same_workdir_and_input_as_direct_checker(self):
        child = self.d/"data"
        child.mkdir()
        for name in ("question","verify.py"):
            (child/name).write_bytes((self.d/name).read_bytes())
        (child/"reading").write_text("5")
        self.cfg["workdir"]="data"
        self.assertEqual(self.record()["latest"]["status"],"unresolved")
        (self.d/"cards").mkdir()
        card = dict(names=[QUESTION],brief=dict(statement=QUESTION),config="../cfg.json")
        (self.d/"cards/item.json").write_text(json.dumps(card))
        r=self.call("--record","-","--run","other","--goal-file","question","--steps","2",
                    "--catalog","cards",entry=self.entry)
        self.assertEqual(r["latest"]["status"],"unresolved")
        self.assertEqual(json.loads((self.d/"other/state.json").read_bytes())["cwd"],str(child.resolve()))
        (child/"reading").write_text("7")
        self.assertEqual(self.call("--retest","other")["findings"][0]["status"],"verified")

    def test_decimal_scientific_claim_survives_json_round_trip(self):
        for text in ["1e-400","-1e500","1.0000000000000001","9.007199254740993e15"]:
            with self.assertRaisesRegex(ValueError, "changes value"):
                parse(('{"value":'+text+'}').encode())
        self.assertEqual(parse(b'{"x":0.10,"y":1e-30,"z":9007199254740993}'),
                         {"x":0.1,"y":1e-30,"z":9007199254740993})

    def test_orphan_response_is_preserved(self):
        self.run.mkdir()
        checkpoint = self.run/"response.json"
        checkpoint.write_text('{"request_id":"old"}')
        self.assertIn("response checkpoint",self.record(ok=False))
        self.assertFalse(self.path.exists())
        self.assertEqual(json.loads(checkpoint.read_text()),{"request_id":"old"})
