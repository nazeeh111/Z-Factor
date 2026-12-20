"""Use the public launcher and a real process verifier across an interrupted recalibration."""
import json
from datetime import date
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "zfactor.py"
CLI = ROOT / "research"
CHECK = '''import json, sys
from pathlib import Path
p = json.load(sys.stdin)
c = p["response"]["certificate"]
group = c["evidence_group"]
with Path("calls").open("a") as log: print(group, file=log)
if Path(group + ".busy").exists(): sys.exit(75)
v = int(Path(group + ".txt").read_text())
ok = v == c["reading"]
print(json.dumps(dict(status=c.get("status","partial") if ok else "unresolved", detail="Read calibrated integer.",
    verified_claim=f"Channel {group} reads {v}." if ok else None,
    assumptions=c.get("assumptions",["metres"]), progress_metric=dict(name="cost", scope="all cases", direction="min", value=v))))
'''


class Lineage(unittest.TestCase):
    def call(self, *args, data=None, ok=True):
        r = subprocess.run([sys.executable, "-IBS", *args], input=json.dumps(data), cwd=self.d,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(ok, r.returncode == 0, r.stderr + r.stdout[:500])
        return json.loads(r.stdout) if ok else r.stderr

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.run = self.d / "research-runs" / "flow"
        self.path = self.run / "state.json"
        (self.d / "verify.py").write_text(CHECK)
        groups = {letter: [letter+".txt"] for letter in "abcd"}
        for letter in groups:
            (self.d / (letter+".txt")).write_text("250")
        settings = dict(verifier=[sys.executable,"verify.py"], evidence_files=["verify.py"],
                        evidence_groups=groups, memory=False)
        (self.d / "settings.json").write_text(json.dumps(settings))
        self.request = self.call(CLI, "--native", "--config", "settings.json", "--run", self.run,
                                 "--steps", "8", "Estimate the four flow channels.")
        self.calls = self.d / "calls"

    def submit(self, letter, parents=(), ok=True, *, fields=None, certificate=None):
        data = dict(request_id=self.request["request_id"], strategy="recompute", claim="estimate",
                    certificate=dict(evidence_group=letter, reading=250), sources=["paper appendix A"])
        data.update(fields or {})
        data["certificate"].update(certificate or {})
        if parents:
            data["depends_on"] = list(parents)
        result = self.call(ENGINE, "submit", self.run, "-", data=data, ok=ok)
        if ok:
            self.request = self.call(ENGINE, "next", self.run)
        return result

    def branch(self):
        self.submit("a")
        self.submit("b",[1])
        self.submit("c",[2])
        self.submit("d")
        self.assertEqual(self.calls.read_text().split(), list("abcd"))
        self.original = json.loads(self.path.read_text())["history"]

    def test_focus_on_one_conclusion_and_its_prerequisites(self):
        self.branch()
        for name in "abcd":
            (self.d/(name+".txt")).write_text("250 ")
        # An unrequested branch would stop the verifier. It should stay stale.
        (self.d/"d.busy").touch()
        for n in ("0", "-1", "5"):
            self.call(CLI, "--retest", self.run, "--attempt", n, ok=False)
        self.assertEqual(self.calls.read_text().split(), list("abcd"))
        change = self.call(CLI, "--trace", self.run, "--impact", "--attempt", "3")
        self.assertEqual(change["target_attempt"], 3)
        self.assertEqual(change["counts"], {"stale": 1, "blocked": 2})
        self.assertEqual([r["attempt"] for r in change["noncurrent"]], [1, 2, 3])
        result = self.call(CLI, "--retest", self.run, "--attempt", "3")
        self.assertEqual(result["target_attempt"], 3)
        self.assertEqual(result["rechecked"], [1, 2, 3])
        self.assertEqual(result["retest_argv"][-2:], ["--attempt", "3"])
        whole = self.call(CLI, "--trace", self.run)["findings"]
        self.assertEqual(result["findings"], whole[:3])
        self.assertEqual(whole[3]["state"], "stale")
        self.assertEqual(self.calls.read_text().split(), list("abcdabc"))
        result = self.call(CLI, "--retest", self.run, "--attempt", "3", "--claims")
        self.assertEqual((result["counts"], result["rechecked"]), ({"current": 3}, []))
        result = self.call(CLI, "--retest", self.run, "--all", "--attempt", "2", "--impact")
        self.assertEqual(result["rechecked"], [1, 2])
        self.assertEqual(self.calls.read_text().split(), list("abcdabcab"))
        (self.d/"a.txt").write_text("251")
        result = self.call(CLI, "--retest", self.run, "--attempt", "3", "--claims")
        self.assertEqual(result["rechecked"], [1])
        self.assertEqual(result["counts"], {"blocked": 2, "unresolved": 1})
        self.assertEqual(result["findings"], [])
        self.assertEqual(json.loads(self.path.read_bytes())["history"], self.original)

    def test_read_current_statements_and_scope_without_receipts(self):
        self.branch()
        original = (self.path.read_bytes(), self.calls.read_bytes())
        full = self.call(CLI, "--trace", self.run)["findings"]
        brief = self.call(CLI, "--trace", self.run, "--claims")
        self.assertEqual(brief["counts"], {"current": 4})
        receipts = {"request_id", "claim_sha256", "certificate_sha256", "dependency_sha256", "evidence_sha256"}
        self.assertEqual(brief["findings"], [{k: v for k, v in r.items() if k not in receipts} for r in full])
        b = brief["findings"][1]
        self.assertEqual((b["depends_on"], b["sources"], b["assumptions"]),
                         ([1], ["paper appendix A"], ["metres"]))
        self.assertEqual(b["progress_metric"]["value"], 250)
        self.assertEqual(b["statement"], "Channel b reads 250.")
        for mode in ("--trace", "--retest"):
            self.call(CLI, mode, self.run, "--claims", "--impact", ok=False)
        self.call(CLI, "--trace", self.run, "--claims", "--against", self.path, ok=False)
        (self.d/"a.txt").unlink()
        affected = self.call(CLI, "--trace", self.run, "--claims")
        self.assertEqual(affected["counts"], {"current": 1, "stale": 1, "blocked": 2})
        self.assertEqual(affected["findings"], brief["findings"][3:])
        self.assertEqual(original, (self.path.read_bytes(), self.calls.read_bytes()))
        absent = self.call(CLI, "--retest", self.run, "--claims")
        self.assertEqual(absent["unavailable"], [1])
        self.assertEqual(absent["findings"], affected["findings"])
        (self.d/"a.txt").write_text("250 ")
        (self.d/"d.txt").write_text("249")
        repaired = self.call(CLI, "--retest", self.run, "--claims")
        self.assertEqual(repaired["counts"], {"current": 3, "unresolved": 1})
        # The number survived, but the updated input digest changes both downstream pins.
        self.assertEqual(repaired["rechecked"], [1, 2, 3, 4])
        self.assertEqual([r["attempt"] for r in repaired["findings"]], [1, 2, 3])
        self.assertEqual(repaired["findings"][0]["recheck"], 1)
        self.call(ENGINE, "context", self.run, "--attempt", "1", "Calibration disputed")
        disputed = self.call(CLI, "--trace", self.run, "--claims")
        self.assertEqual(disputed["findings"], [])
        self.assertEqual(disputed["counts"]["disputed"], 1)
        self.assertEqual(json.loads(self.path.read_text())["history"], self.original)

    def test_impact_of_independent_changes_and_converging_premises(self):
        self.submit("a")
        self.submit("b")
        self.submit("c", [1, 2])
        self.submit("d", [1, 3])
        before = self.path.read_bytes()
        self.assertEqual(self.call(CLI, "--trace", self.run, "--impact")["noncurrent"], [])
        for letter in "ac":
            (self.d/(letter+".txt")).write_text("250 ")
        (self.d/"b.txt").unlink()
        summary = self.call(CLI, "--trace", self.run, "--impact")
        self.assertEqual(summary["counts"], {"stale": 2, "blocked": 2})
        self.assertEqual(summary["remaining"], 4)
        a, b, c, d = summary["noncurrent"]
        self.assertEqual([r["changed_inputs"] for r in (a, b, c)], [["a.txt"], ["b.txt"], ["c.txt"]])
        self.assertNotIn("unavailable_inputs", a)
        self.assertEqual(b["unavailable_inputs"], ["b.txt"])
        self.assertNotIn("unavailable_inputs", c)
        self.assertEqual(c["invalidated_by"], [1, 2])
        self.assertEqual(d["invalidated_by"], [1, 3])
        self.assertNotIn("changed_inputs", d)
        self.call(CLI, "--trace", self.run, "--impact", "--against", self.path, ok=False)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(self.calls.read_text().split(), list("abcd"))

        missing = self.call(CLI, "--retest", self.run, "--impact")
        self.assertEqual(missing["rechecked"], [1])
        self.assertEqual(missing["unavailable"], [2])
        self.assertEqual(missing["noncurrent"][0]["unavailable_inputs"], ["b.txt"])
        self.assertEqual(missing["noncurrent"][1]["invalidated_by"], [1, 2])
        self.assertEqual(missing["noncurrent"][1]["changed_inputs"], ["c.txt"])
        (self.d/"b.txt").write_text("250 ")
        result = self.call(CLI, "--retest", self.run, "--impact")
        self.assertEqual(result, dict(counts={"current": 4}, rechecked=[2, 3, 4], noncurrent=[], remaining=4))
        self.assertEqual(json.loads(before)["history"], json.loads(self.path.read_bytes())["history"])
        self.assertEqual(self.calls.read_text().split(), list("abcdabcd"))

    def test_missing_input_does_not_starve_an_independent_branch(self):
        self.branch()
        (self.d/"a.txt").unlink()
        (self.d/"d.txt").write_text("250 ")
        result = self.call(CLI, "--retest", self.run)
        self.assertEqual(result["rechecked"], [4])
        self.assertEqual([r["state"] for r in result["findings"]], ["stale", "blocked", "blocked", "current"])
        self.assertEqual(result["unavailable"], [1])
        self.assertIn("a.txt", result["findings"][0]["reason"])
        self.assertEqual(self.call(CLI, "--retest", self.run, "--all")["rechecked"], [4])
        (self.d/"a.txt").write_text("250 ")
        restored = self.call(CLI, "--retest", self.run)
        self.assertNotIn("unavailable", restored)
        self.assertEqual(restored["rechecked"], [1, 2, 3])
        self.assertEqual(self.calls.read_text().split(), list("abcdddabc"))
        self.assertEqual(json.loads(self.path.read_bytes())["history"], self.original)

    def test_missing_common_input_leaves_all_receipts_intact(self):
        self.branch()
        (self.d/"verify.py").unlink()
        before = self.path.read_bytes()
        result = self.call(CLI, "--retest", self.run, "--all")
        self.assertEqual(result["unavailable"], [1, 4])
        self.assertEqual(result["rechecked"], [])
        self.assertEqual(self.calls.read_text().split(), list("abcd"))
        self.assertEqual(before, self.path.read_bytes())

    def test_retest_after_commit_before_checkpoint_cleanup(self):
        self.submit("a")
        checkpoint = self.run/"response.json"
        original = json.loads(self.path.read_bytes())["history"][0]["response"]
        checkpoint.write_text(json.dumps(original))
        (self.d/"a.txt").write_text("250 ")
        result = self.call(CLI, "--retest", self.run)
        self.assertEqual(result["rechecked"], [1])
        self.assertFalse(checkpoint.exists())
        self.assertEqual(result["remaining"], 7)
        self.assertEqual(self.calls.read_text().split(), ["a", "a"])
        for changed in [dict(original, claim="different"), dict(original, request_id=self.request["request_id"])]:
            checkpoint.write_text(json.dumps(changed))
            self.assertIn("saved response", self.call(CLI, "--retest", self.run, "--all", ok=False))
            self.assertEqual(json.loads(checkpoint.read_bytes()), changed)
        self.assertEqual(self.calls.read_text().split(), ["a", "a"])

    def test_transitive_drift_noop_and_fresh(self):
        self.branch()
        before = self.path.read_bytes()
        self.assertEqual(self.call(CLI,"--retest",self.run)["rechecked"], [])
        self.assertEqual(self.path.read_bytes(),before)
        (self.d/"a.txt").write_text("250\n")
        trace = self.call(CLI,"--trace",self.run)
        self.assertEqual([r["state"] for r in trace["findings"]],["stale","blocked","blocked","current"])
        self.assertEqual(trace["findings"][2]["depends_on"],[2])
        self.assertEqual(trace["findings"][2]["dependency_sha256"]["2"],trace["findings"][1]["claim_sha256"])
        self.assertEqual(trace["findings"][0]["progress_metric"]["value"],250)
        self.assertEqual(trace["findings"][1]["request_id"],self.original[1]["response"]["request_id"])
        self.assertEqual(trace["retest_argv"],[str(CLI),"--retest",str(self.run.resolve()),"--all"])
        self.assertEqual(trace["findings"][0]["sources"],["paper appendix A"])
        self.assertEqual(trace["findings"][0]["assumptions"],["metres"])
        self.assertEqual(self.path.read_bytes(),before)
        summary=self.call(CLI,"--retest",self.run)
        self.assertEqual(summary["rechecked"],[1,2,3])
        for i in range(3):
            self.assertNotEqual(summary["findings"][i]["claim_sha256"],trace["findings"][i]["claim_sha256"])
        self.assertEqual(summary["findings"][3],trace["findings"][3])
        self.assertEqual(self.calls.read_text().split(),list("abcdabc"))
        self.assertEqual(summary["remaining"],4)
        self.assertEqual(json.loads(self.path.read_text())["history"],self.original)
        full=self.call(CLI,"--retest",self.run,"--all")
        self.assertEqual(full["rechecked"],[1,2,3,4])
        self.assertEqual(self.calls.read_text().split(),list("abcdabcabcd"))
        # Full re-verification supplies four new locators for the same scientific findings.
        self.assertEqual([r.get("recheck") for r in summary["findings"]], [1,2,3,None])
        expected = [dict(row, recheck=i) for i,row in enumerate(summary["findings"],4)]
        self.assertEqual(expected, full["findings"])
        self.assertEqual(self.call(CLI,"--trace",self.run)["findings"], expected)

    def test_contradiction_does_not_promote_descendants(self):
        self.branch()
        (self.d/"a.txt").write_text("7")
        self.assertTrue(self.call(ENGINE,"status",self.run,"--attempt","3")["effective_check"]["needs_recheck"])
        summary=self.call(CLI,"--retest",self.run)
        self.assertEqual(summary["rechecked"],[1])
        self.assertEqual([r["state"] for r in summary["findings"]],["unresolved","blocked","blocked","current"])
        self.assertEqual(self.calls.read_text().split(),list("abcda"))
        self.assertIn("pending", self.call(CLI,"--export",self.run,"--attempt","3","--out","b.zip",ok=False))
        self.assertFalse((self.d/"b.zip").exists())
        (self.d/"a.txt").write_text("250 ")
        self.assertEqual(self.call(CLI,"--retest",self.run)["rechecked"],[1,2,3])

    def test_detached_replay_checks_every_ancestor_and_omits_other_panels(self):
        self.branch()
        self.call(CLI,"--export",self.run,"--attempt","3","--out","current.zip","--test-replay")
        with ZipFile(self.d/"current.zip") as f:
            manifest=json.loads(f.read("manifest.json"))
            self.assertEqual(manifest["format"],2)
            self.assertEqual([x["source_record"]["attempt"] for x in manifest["support"]],[1,2])
            self.assertEqual(set(manifest["registered_evidence"]),{"work/verify.py","work/a.txt","work/b.txt","work/c.txt"})
            self.assertNotIn("work/d.txt",f.namelist())
            self.assertEqual(json.loads(f.read("request.json"))["premises"]["2"]["verified_claim"],
                             "Channel b reads 250.")
        self.assertEqual(self.calls.read_text().split(),list("abcd"))

    def test_conflicting_context_and_interruption(self):
        self.branch()
        (self.d/"a.txt").write_text("250 ")
        (self.d/"b.busy").touch()
        self.call(CLI,"--retest",self.run,ok=False)
        self.assertEqual(self.calls.read_text().split(),list("abcdab"))
        (self.d/"b.busy").unlink()
        self.assertEqual(self.call(CLI,"--retest",self.run)["rechecked"],[2,3])
        self.call(ENGINE,"context",self.run,"--attempt","1","Calibration disputed")
        summary=self.call(CLI,"--retest",self.run)
        self.assertEqual([r["state"] for r in summary["findings"]],["disputed","blocked","blocked","current"])
        self.assertNotIn("Calibration disputed",json.dumps(summary))

    def test_dependency_must_be_checked_earlier_and_group_declared(self):
        for parents in [[1],[True],[0],[-1],["1"]]:
            self.assertIn("depends_on",self.submit("a",parents,ok=False))
        self.assertIn("evidence_group",self.submit("z",ok=False))
        self.assertFalse((self.run/"response.json").exists())
        self.submit("a")
        self.assertIn("depends_on",self.submit("b",[1,1],ok=False))
        self.assertEqual(self.submit("b",[1])["status"],"partial")

    def test_interrupted_child_then_revised_parent_can_resume(self):
        self.submit("a")
        (self.d / "b.busy").touch()
        self.submit("b", [1], ok=False)
        self.assertTrue((self.run / "response.json").exists())
        (self.d / "b.busy").unlink()
        (self.d / "a.txt").write_text("250 ")
        self.request = self.call(CLI, "--resume", self.run)
        self.assertEqual(self.request["remaining"], 6)
        self.assertFalse((self.run / "response.json").exists())
        trace = self.call(CLI, "--retest", self.run)
        self.assertEqual(trace["rechecked"], [1])
        self.assertEqual(trace["findings"][1]["state"], "unregistered")
        self.assertEqual(self.calls.read_text().split(), ["a","b","a"])
        self.call(ENGINE,"recheck",self.run,"--attempt", "2")
        self.assertEqual(self.call(CLI, "--trace", self.run)["findings"][1]["state"], "current")

    def test_no_default_group_and_malformed_model_attempt_costs_one_round(self):
        data = dict(request_id=self.request["request_id"], strategy="prose", claim="absent")
        self.assertIn("evidence_group", self.call(ENGINE,"submit",self.run,"-",data=data,ok=False))
        self.assertFalse((self.run/"response.json").exists())
        settings = json.loads((self.d / "settings.json").read_text())
        settings["model"] = [sys.executable, "model.py"]
        (self.d/"m.json").write_text(json.dumps(settings))
        (self.d/"model.py").write_text(
            'import sys,json\nwith open("calls","a") as f: print("bad",file=f)\n'
            'print(json.dumps(dict(request_id=json.load(sys.stdin)["request_id"],'
            'strategy="solve",claim="x",certificate={"evidence_group":"none"})))')
        run = self.run.with_name("trial")
        self.call(CLI,"--config","m.json","--run",run,"--steps","1","Estimate channel a.")
        self.call(CLI,"--resume",run)
        self.assertEqual(self.calls.read_text().split(),["bad"])
        state = json.loads((run/"state.json").read_text())
        self.assertEqual(state["status"],"exhausted")
        self.assertEqual(state["history"][0]["origin"],"invalid model output")

    def test_missing_pins_and_idempotent_configuration(self):
        self.submit("a")
        self.submit("b",[1])
        before = self.path.read_bytes()
        self.call(ENGINE,"equip",self.run,"--config","settings.json")
        self.assertEqual(self.path.read_bytes(),before)
        self.call(ENGINE,"recheck",self.run,"--attempt","2","--config","settings.json")
        record = json.loads(self.path.read_text())
        self.assertEqual(record["pending"]["request_id"], self.request["request_id"])
        self.assertFalse(record.get("configuration_history"))
        del record["rechecks"][-1]["check"]["dependency_sha256"]
        self.path.write_text(json.dumps(record))
        self.assertTrue(self.call(ENGINE,"status",self.run)["latest"]["needs_recheck"])
        self.assertEqual(self.call(CLI,"--trace",self.run)["findings"][-1]["state"],"blocked")
        self.call(CLI,"--export",self.run,"--attempt","2","--out","bad.zip",ok=False)
        self.assertEqual(self.call(CLI,"--retest",self.run)["rechecked"],[2])

    def test_conditional_chain_requires_assumptions_and_preserves_them(self):
        condition = dict(status="conditional",assumptions=["dry day"])
        self.submit("a", certificate=condition)
        self.assertEqual(self.submit("b",[1],certificate={"status":"verified"})["status"],"unresolved")
        self.assertEqual(self.submit("c",[1],certificate={"status":"conditional"})["status"],"unresolved")
        result = self.submit("d",[1],certificate=condition)
        self.assertEqual(result["status"],"conditional")
        self.assertEqual(result["assumptions"],["dry day"])
        self.call(CLI,"--export",self.run,"--attempt","4","--out","dry.zip","--test-replay")

    def test_temperature_limit_reaches_every_checker_and_detached_replay(self):
        (self.d / "verify.py").write_text('''import json, sys
from pathlib import Path
p = json.load(sys.stdin)
group = p["response"]["certificate"]["evidence_group"]
if group == "a":
    limit = "Only below " + Path("a.txt").read_text() + " degrees C."
else:
    limit = " ".join(q.get("detail", "Missing") for q in p["premises"].values())
print(json.dumps(dict(status="conditional", verified_claim=group, detail=limit, assumptions=["Calibrated"])))
''')
        source = self.d / "a.txt"
        source.write_text("20")
        self.submit("a", fields={"claim": "PRIVATE PROPOSAL"})
        self.submit("b", [1])
        self.submit("c", [1, 2])
        for temp in ("20", "10"):
            if temp == "10":
                source.write_text(temp)
                impact = self.call(CLI, "--trace", self.run, "--impact")
                self.assertEqual(impact["counts"], {"stale": 1, "blocked": 2})
                self.assertEqual(self.call(CLI, "--retest", self.run)["rechecked"], [1, 2, 3])
            limit = f"Only below {temp} degrees C."
            for view in ([], ["--claims"]):
                trace = self.call(CLI, "--trace", self.run, *view)
                self.assertEqual([row.get("detail") for row in trace["findings"]],
                                 [limit, limit, limit + " " + limit])
                self.assertEqual(trace["remaining"], 5)
            self.call(CLI, "--export", self.run, "--attempt", "3", "--out", temp+".zip", "--test-replay")
            with ZipFile(self.d / (temp+".zip")) as archive:
                package = b"".join(archive.read(n) for n in archive.namelist())
                self.assertNotIn(b"PRIVATE PROPOSAL", package)
                self.assertNotIn(limit.encode(), package)
                manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(manifest["format"], 3)
                self.assertEqual(manifest["replay_validation"], "matched_in_fresh_directory")
                request = json.loads(archive.read("request.json"))
                self.assertEqual(request["premises"]["1"]["conditional_detail_sha256"],
                                 manifest["support"][0]["conditional_detail_sha256"])
                instructions = archive.read("REPRODUCE.md").decode().split("```sh\n", 1)[1].split("```", 1)[0]
                archive.extractall(self.d / temp)
            result = subprocess.run(["sh", "-eu"], cwd=self.d / temp, text=True, input=instructions,
                                    capture_output=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(limit + " " + limit, result.stdout)
            detached = self.d / temp / "work" / "verify.py"
            detached.write_text(detached.read_text().replace("verified_claim=group", "verified_claim='other'"))
            changed = subprocess.run(["sh", "-eu"], cwd=self.d / temp, text=True, input=instructions,
                                     capture_output=True, timeout=60)
            self.assertNotEqual(changed.returncode, 0)
            self.assertIn("Changed verdict in support/1.json", changed.stderr)

    def test_identical_restoration_reuses_verified_objective_without_another_round(self):
        self.submit("a")
        self.submit("b", [1])
        self.submit("c", [2], certificate={"status": "verified"})
        original = json.loads(self.path.read_bytes())["history"]
        source = self.d / "a.txt"
        source.write_text("7")
        self.assertEqual(self.call(CLI, "--retest", self.run)["rechecked"], [1])
        self.assertEqual(self.call(CLI, "--resume", self.run)["remaining"], 5)
        source.write_text("250")
        report = self.call(CLI, "--retest", self.run, "--claims")
        self.assertEqual(report["rechecked"], [1])
        self.assertEqual(report["counts"], {"current": 3})
        self.assertEqual(self.call(CLI, "--resume", self.run)["status"], "verified")
        self.assertEqual(self.call(CLI, "--progress", self.run)["status"], "verified")
        state = json.loads(self.path.read_bytes())
        self.assertIsNone(state["pending"])
        self.assertEqual(state["history"], original)
        self.assertEqual(self.calls.read_text().split(), list("abcaa"))

    def test_restored_premise_does_not_close_a_disputed_or_different_result(self):
        self.submit("a")
        self.submit("b", [1], certificate={"status":"verified"})
        a, b = self.d / "a.txt", self.d / "b.txt"
        a.write_text("7")
        self.call(ENGINE, "recheck", self.run, "--attempt", "1")
        b.write_text("9")
        a.write_text("250")
        self.call(ENGINE, "recheck", self.run, "--attempt", "1")
        self.assertEqual(self.call(CLI, "--resume", self.run)["remaining"], 6)
        b.write_text("250")
        self.call(ENGINE, "context", self.run, "--attempt", "2", "Wrong sensor identity.")
        self.call(CLI, "--retest", self.run)
        self.assertEqual(self.call(CLI, "--resume", self.run)["remaining"], 6)
        self.assertEqual(self.calls.read_text().split(), list("abaa"))

    def test_correction_of_upstream_premise_reopens_verified_objective(self):
        self.submit("a")
        self.submit("b",[1],certificate=dict(status="verified"))
        self.assertEqual(json.loads(self.path.read_text())["status"], "verified")
        (self.d / "a.txt").write_text("7")
        self.assertEqual(self.call(CLI,"--retest",self.run)["rechecked"], [1])
        self.assertEqual(self.call(CLI,"--resume",self.run)["remaining"],6)
        (self.d / "a.txt").write_text("250 ")
        self.assertEqual(self.call(CLI,"--retest",self.run)["rechecked"], [1,2])
        self.assertEqual(json.loads(self.path.read_text())["status"],"verified")
        result = self.call(ENGINE,"context",self.run,"--attempt","1","Calibration disputed.")
        self.assertTrue(result["completion_reopened"])
        self.assertEqual(self.call(CLI,"--resume",self.run)["remaining"],6)

    def test_record_page_refreshed_without_altering_history(self):
        self.submit("a")
        self.submit("b",[1])
        call = dict(name=self.request["recorded_attempts"]["tool"],
                    input=dict(record="attempt",attempt=2,page=1))
        data = dict(request_id=self.request["request_id"],strategy="read",claim="inspect",tool_call=call)
        self.call(ENGINE,"submit",self.run,"-",data=data)
        original = json.loads(self.path.read_text())["history"]
        (self.d / "a.txt").write_text("7")
        self.call(CLI,"--retest",self.run)
        result = self.call(CLI,"--resume",self.run)
        page = result["previous"][-1]["check"]["observation"]
        self.assertEqual(json.loads(page["json_text"])["effective_check"]["status"],"unresolved")
        self.assertEqual(json.loads(self.path.read_text())["history"],original)

    def test_supplementary_claim_rechecks_its_selected_files(self):
        first = self.request["request_id"]
        self.submit("a")
        candidate = dict(request_id=first,certificate=dict(evidence_group="b",reading=250))
        (self.d / "claim.json").write_text(json.dumps(candidate))
        args = (ENGINE,"check-claim",self.run,"--attempt","1","--config","settings.json","--certificate","claim.json")
        check = self.call(*args)["check"]
        self.assertEqual(set(check["evidence_sha256"]),{"verify.py","b.txt"})
        (self.d / "b.txt").write_text("7")
        self.call(*args,ok=False)
        self.assertEqual(self.calls.read_text().split(),["a","b","b"])

    def test_cross_group_controls_are_inputs_to_the_verdict(self):
        settings = json.loads((self.d / "settings.json").read_text())
        settings["evidence_files"].append("controls.json")
        settings["verifier_controls"] = "controls.json"
        cases = [dict(name=status,certificate=dict(evidence_group="b",reading=value),expected_status=status)
                 for value,status in [(250,"partial"), (7,"unresolved")]]
        (self.d / "controls.json").write_text(json.dumps({"cases":cases}))
        (self.d / "suite.json").write_text(json.dumps(settings))
        (self.d / "goal").write_text("Estimate the four flow channels.")
        report = self.call(ROOT/"integrations/check_controls.py","--config","suite.json",
                           "--goal-file","goal","--controls","controls.json")
        self.assertTrue(report["passed"])
        self.request = self.call(ENGINE,"equip",self.run,"--config","suite.json","--next")
        self.assertEqual(self.submit("a")["status"],"partial")
        (self.d / "b.txt").write_text("7")
        trace = self.call(CLI,"--retest",self.run)
        self.assertEqual(trace["rechecked"],[1])
        self.assertEqual(trace["findings"][0]["state"],"unresolved")

    def test_strong_prior_survives_weaker_intake_and_later_dispute(self):
        def assessment(value):
            return dict(phase="intake",scope="Calibration tests",coverage={
                k:dict(status="checked",detail="table") for k in ("literature","status","overlap")},
                sources=[dict(title="Channel bound",url=f"https://example.org/{value}?private=omit",
                              observation="Table reference",version="v1",accessed_on=date.today().isoformat())],
                prior_bounds=[dict(source=1,locator="Table 1",derivation="Sum all channel estimates.",
                    assumptions=["metres"],metric=dict(name="cost",scope="all cases",direction="min",value=value))])
        settings = json.loads((self.d/"settings.json").read_bytes())
        (self.d/"live.json").write_text(json.dumps(dict(settings,live_research=True)))
        self.request = self.call(ENGINE,"equip",self.run,"--config","live.json","--next")
        self.submit("a",fields={"research_check":assessment(255)})
        self.assertEqual(self.call(ENGINE,"status",self.run)["prior_work"]["signed_gain"],"5")
        self.submit("b",fields={"research_check":assessment(247)})
        self.submit("c",fields={"research_check":assessment(255)})
        review = self.call(CLI,"--trace",self.run)["findings"]
        self.assertEqual([r["prior_work"]["signed_gain"] for r in review],["-3"]*3)
        self.assertEqual(review[0]["prior_work"]["phase"],"later_review")
        focused = self.call(CLI, "--trace", self.run, "--attempt", "1")
        self.assertEqual(focused["findings"], review[:1])
        self.assertEqual(len(focused["source_assessments"]), 3)
        initial = review[0]["prior_work"]["earlier_numeric_comparison"]
        self.assertEqual((initial["metric"]["value"], initial["signed_gain"]), (255, "5"))
        self.assertEqual(review[0]["prior_work"]["relation"], "prior_implies_candidate")
        self.assertNotIn("earlier_numeric_comparison", review[1]["prior_work"])
        self.assertEqual(review[1]["prior_work"]["relation"],"prior_implies_candidate")
        paper = self.call(ROOT/"integrations/manuscript.py",self.run)
        self.assertEqual(paper["primary"]["prior_work"]["baseline"]["metric"]["value"],247)
        self.assertNotIn("private=omit",json.dumps(paper))
        self.call(ENGINE,"context",self.run,"--attempt","3","Withdraw the latest source.")
        self.assertEqual(self.call(ENGINE,"status",self.run)["prior_work"]["relation"],"unchecked")
        full = self.call(CLI,"--trace",self.run)
        self.assertEqual([a["attempt"] for a in full["source_assessments"]
                          if a.get("later_researcher_context")], [3])
        remaining = full["findings"]
        self.assertEqual(remaining[0]["prior_work"]["baseline"]["assessment_attempt"],2)
        self.assertEqual(remaining[2]["state"],"disputed")

        # Revisit channel a. Keep its first tied certificate and attach the later b assessment.
        self.request = self.call(ENGINE, "next", self.run)
        self.submit("a")
        before = self.path.read_bytes(), self.calls.read_bytes()
        best = self.call(CLI, "--progress", self.run)["best_checked"]
        self.assertEqual(best["attempt"], 1)
        prior = best["prior_work"]
        self.assertEqual((prior["phase"], prior["relation"]), ("later_review", "prior_implies_candidate"))
        self.assertEqual((prior["signed_gain"], prior["earlier_signed_gain"]), ("-3", "5"))
        self.assertEqual((prior["baseline"]["attempt"], prior["baseline"]["value"]), (2, 247))
        note = subprocess.check_output([sys.executable, "-BS", ENGINE, "report", self.run, "--handoff"],
                                       cwd=self.d, text=True, timeout=120)
        self.assertIn("prior work already implies", note)
        self.assertIn("recorded after the attempt", note)
        self.assertIn("#/history/1/research/assessment/sources/0", note)
        self.assertNotIn("private=omit", note + json.dumps(best))
        self.assertEqual((self.path.read_bytes(), self.calls.read_bytes()), before)
        self.call(ENGINE, "context", self.run, "--attempt", "2", "The second source was for a different tariff.")
        revised = self.call(CLI, "--progress", self.run)["best_checked"]["prior_work"]
        self.assertEqual((revised["baseline"]["value"], revised["relation"]), (255, "candidate_improvement"))

    def test_post_run_qualified_match_needs_the_same_experimental_settings(self):
        for path in (1, 2):
            self.submit("a",certificate=dict(status="conditional", assumptions={"path":path}))
        original = self.call(CLI,"--trace",self.run)
        statements = [r["statement"] for r in original["findings"]]
        self.assertEqual(statements[0],statements[1])
        source = dict(title="Source",url="https://example.org/data",version="1",observation="First path",
                      accessed_on=date.today().isoformat())
        check = dict(phase="novelty",candidate=statements[0],scope="First path",sources=[source],
                     coverage={k:dict(status="checked",detail="read") for k in ("literature","status","overlap")})
        review = self.d/"review.json"
        before = self.path.read_bytes(),self.calls.read_bytes()
        for conditions, hits in [({"path":1},[1]), ({"path":2},[2]), ({"path":True},[]), (None,[])]:
            match = dict(source=1,locator="Table 1",published_result=statements[0],
                         relation="implies_candidate",reasoning="Use the matching setting.")
            if conditions is not None:
                match["assumptions"] = conditions
            review.write_text(json.dumps(dict(check,comparison=match)))
            out = self.call(CLI,"--trace",self.run,"--against",review)
            self.assertEqual([r["attempt"] for r in out["findings"] if "post_run" in r], hits)
            self.assertEqual(out["post_run_assessment"]["comparison"], match)
        self.assertEqual((self.path.read_bytes(),self.calls.read_bytes()),before)

    def test_post_run_comparison_leaves_ledger_and_scope_intact(self):
        self.branch()
        review = self.d / "review.json"
        sources = [dict(title="Reference", url="https://example.org/results", observation="Table entry.",
                        version="1", accessed_on=date.today().isoformat())]
        bound = dict(source=1, locator="Table 1", derivation="Add the channel minima.", assumptions=["metres"],
                     metric=dict(name="cost", scope="all cases", direction="min", value=247))
        value = dict(phase="intake", scope="Look for a stronger reference.", sources=sources,
                     coverage={k:dict(status="checked",detail="read") for k in ("literature","status","overlap")},
                     prior_bounds=[bound])
        def against(payload):
            review.write_text(json.dumps(payload))
            return self.call(CLI, "--trace", self.run, "--against", review)

        saved = self.path.read_bytes(), self.calls.read_bytes()
        original = self.call(CLI, "--trace", self.run)
        result = against(value)
        self.assertEqual(len(result.pop("post_run_assessment")["input_sha256"]),64)
        for row in result["findings"]:
            assessment = row.pop("post_run")
            self.assertEqual((assessment["phase"],assessment["relation"],assessment["signed_gain"]),
                             ("post_run","prior_implies_candidate","-3"))
        self.assertEqual(result,original)
        bound["metric"]["value"] = 255
        self.assertEqual(against(value)["findings"][0]["post_run"]["relation"],"weaker_reference")
        bound["assumptions"] = ["feet"]
        self.assertEqual(against(value)["findings"],original["findings"])
        bound["assumptions"] = ["metres"]
        bound["metric"]["scope"] = "subset"
        self.assertEqual(against(value)["findings"],original["findings"])
        comparison = dict(source=1,locator="Theorem 3",published_result="All readings equal 250.",
                          relation="implies_candidate",reasoning="Apply the result to channel d.")
        narrower = dict(value,phase="novelty",comparison=comparison,candidate=original["findings"][3]["statement"])
        self.assertEqual(against(narrower)["findings"], original["findings"])
        comparison["assumptions"] = ["feet"]
        self.assertEqual(against(narrower)["findings"], original["findings"])
        comparison["assumptions"] = ["metres"]
        marked = against(narrower)["findings"]
        self.assertEqual([row["attempt"] for row in marked if "post_run" in row], [4])
        self.assertEqual(marked[3]["post_run"]["relation"],"reported_prior_implication")
        bound["metric"]["scope"] = "all cases"
        (self.d/"a.txt").write_text("401")
        self.assertEqual([row["attempt"] for row in against(value)["findings"] if "post_run" in row], [4])
        review.write_text(json.dumps(dict(value, prior_bounds=[dict(bound, source=2)])))
        self.call(CLI,"--trace",self.run,"--against",review,ok=False)
        self.assertEqual(saved,(self.path.read_bytes(), self.calls.read_bytes()))
