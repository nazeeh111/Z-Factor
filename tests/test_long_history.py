"""A saved dependency belongs to one reader snapshot. New observations must be visible."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import xfactor
from integrations import lineage, reproduce_package


class History(unittest.TestCase):
    def setUp(self):
        work=TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root=Path(work.name)
        for name in ("common","red","blue"):
            (self.root/name).write_text(name)
        self.config=dict(verifier=["unused"],evidence_files=["common"],
                         evidence_groups=dict(red=["red"],blue=["blue"]))
        self.state=dict(id="trial",cwd=str(self.root),history=[],config=self.config,
                        steps=5000,status="active",objective="Follow measurements.")

    def add(self, group, *parents):
        history=self.state["history"]
        answer=dict(request_id=f"r-{len(history)+1}",certificate=dict(evidence_group=group))
        check=dict(status="partial",detail="Arithmetic.",verified_claim=str(len(history)+1),
                   evidence_sha256=xfactor.evidence_snapshot(self.root,["common",group]))
        if parents:
            answer["depends_on"]=list(parents)
            check["dependency_sha256"]={str(i):lineage.claim_digest(**history[i-1]) for i in parents}
        history.append(dict(response=answer,check=check))

    def test_chain_beyond_the_call_stack_preserves_all_links(self):
        self.add("red")
        # Use actual files and claim hashes. Avoid repeated disk reads while building the fixture.
        value=xfactor.evidence_snapshot(self.root,["common","blue"])
        with patch.object(xfactor,"evidence_snapshot",return_value=value):
            for i in range(1,1200):
                self.add("blue",i)
        self.assertEqual(xfactor.attempt_receipt(self.state,1200)["evidence_status"],"current")
        self.assertEqual(lineage.selection(self.state,1200),list(range(1,1201)))
        (self.root/"red").write_text("a change at the first vertex")
        self.assertEqual(xfactor.attempt_receipt(self.state,1200)["evidence_status"],"stale")
        (self.root/"red").write_text("red")
        self.state["history"][500]["response"]["depends_on"]=[1001]
        with self.assertRaises(ValueError):
            lineage.selection(self.state,1200)
        self.assertEqual(xfactor.attempt_receipt(self.state,1200)["evidence_status"],"stale")

    def diamond(self):
        self.add("red")
        self.add("blue",1)
        self.add("blue",1)
        self.add("blue",3,2)

    def test_target_rejects_noncertificates_and_deduplicates_a_diamond(self):
        self.diamond()
        self.assertEqual(lineage.selection(self.state,4),[1,2,3,4])
        for bad in (True,-1,5,2.0):
            with self.assertRaises(ValueError):
                lineage.selection(self.state,bad)
        self.state["history"][0]["response"]["certificate"]=None
        with self.assertRaisesRegex(ValueError,"not a certificate"):
            list(lineage.rows(self.state,attempt=4))
        with self.assertRaisesRegex(ValueError,"not a certificate"):
            lineage.selection(self.state,1)

    def test_export_checks_shared_ancestors_once_and_reopens_inputs_next_time(self):
        self.diamond()
        self.state["rechecks"] = [dict(attempt=i, revision=0, check=self.state["history"][i-1]["check"])
                                  for i in (1, 4, 1)]
        record = self.root / "state.json"
        record.write_text(json.dumps(self.state))
        output = self.root / "result.zip"
        with patch.object(lineage, "claim_digest", wraps=lineage.claim_digest) as hashed:
            reproduce_package.export(self.root, output, attempt=4)
            self.assertEqual(hashed.call_count, 3)
        with ZipFile(output) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["source_record"]["recheck"], 2)
            refs = [item["source_record"] for item in manifest["support"]]
            self.assertEqual([ref["attempt"] for ref in refs], [1, 2, 3])
            self.assertEqual(refs[0]["recheck"], 3)
        (self.root / "red").write_text("withdrawn")
        with self.assertRaisesRegex(ValueError, "pending"):
            reproduce_package.export(self.root, self.root / "stale.zip", attempt=4)
        self.assertFalse((self.root / "stale.zip").exists())
        self.assertEqual(json.loads(record.read_bytes()), self.state)

    def test_old_inference_missing_a_conditional_detail_needs_retest(self):
        self.add("red")
        source, = self.state["history"]
        source["check"].update(status="conditional", assumptions=["Calibrated"], detail="Below 20 C.")
        self.add("blue", 1)
        child = self.state["history"][1]["check"]
        child.update(status="conditional", assumptions=["Calibrated"])
        response = source["response"]
        old = [response["request_id"], response["certificate"], xfactor.scientific_fields(source["check"])]
        child["dependency_sha256"]["1"] = lineage.digest(old)
        self.assertEqual(lineage.impact(self.state)["counts"], {"current": 1, "blocked": 1})
        self.assertEqual(xfactor.attempt_receipt(self.state, 2)["evidence_status"], "stale")

    def test_invalid_path_does_not_taint_a_sibling_or_another_ledger(self):
        self.add("red")
        self.add("blue")
        self.add("blue",1,2)
        self.add("blue",2)
        self.add("red",1)
        other=deepcopy(self.state)
        self.state["history"][0]["check"]["verified_claim"]="Unsupported statement"
        snapshots={}
        for state,number,expect in ((self.state,3,"stale"), (self.state,4,"current"),
                                    (other,3,"current"), (self.state,5,"stale")):
            with self.subTest(number=number):
                self.assertEqual(xfactor.attempt_receipt(state,number,snapshots)["evidence_status"],expect)
        other["rechecks"]=[dict(attempt=1,revision=0,check=dict(status="unresolved",detail="Rejected."))]
        self.assertEqual(xfactor.attempt_receipt(other,3,snapshots)["evidence_status"],"stale")

    def test_each_lookup_keeps_one_index_and_forgets_it_across_edits(self):
        self.add("red")
        self.add("blue", 1)
        snapshots = {}
        old = xfactor.attempt_checks(self.state, snapshots)
        self.assertIs(old, xfactor.attempt_checks(self.state, snapshots))
        support = deepcopy(self.state["history"][0]["check"])
        self.state["rechecks"] = [dict(attempt=1, revision=0, check=support)]
        new = xfactor.attempt_checks(self.state, snapshots)
        self.assertIsNot(old, new)
        self.assertEqual(xfactor.attempt_receipt(self.state, 1, snapshots)["recheck"], 1)
        other = deepcopy(self.state)
        other["rechecks"][0]["check"]["verified_claim"] = "changed statement"
        self.assertIsNot(new, xfactor.attempt_checks(other, snapshots))
        self.assertEqual(xfactor.attempt_receipt(other, 2, snapshots)["evidence_status"], "stale")
        self.assertEqual(xfactor.attempt_receipt(self.state, 2, snapshots)["evidence_status"], "current")
        self.state["configuration_history"] = [dict(config=self.config, attempts=2, cwd=str(self.root))]
        check = xfactor.attempt_receipt(self.state, 2, snapshots)
        self.assertEqual(check["evidence_status"], "superseded")
        self.assertNotIn("recheck", check)

    def test_unavailable_parent_does_not_block_a_different_branch(self):
        self.add("red")
        self.add("blue")
        self.add("blue",1,2)
        self.add("blue",2)
        self.add("blue",3)
        self.state["history"][0]["check"]=dict(status="unresolved",detail="Missing.")
        rows=list(lineage.rows(self.state))
        self.assertEqual([r["state"] for r in rows],["unregistered","current","blocked","current","blocked"])

    def test_retest_refreshes_all_files_after_a_checker(self):
        self.add("blue")
        self.add("red")
        self.add("blue")
        (self.root/"red").write_text("changed")
        called=[]
        def recheck(root,state,i,response):
            called.append(i)
            if i==2:
                (root/"blue").write_text("new source since checking row one")
            measured=xfactor.evidence_snapshot(root,lineage.files(self.config,response))
            result=dict(state["history"][i-1]["check"],evidence_sha256=measured)
            state.setdefault("rechecks",[]).append(dict(attempt=i,revision=0,check=result))
        with patch.object(xfactor,"recheck_attempt",recheck):
            result=lineage.retest(self.root,self.state,fresh=False)
        self.assertEqual(called,[2,3])
        self.assertEqual([r["state"] for r in result["findings"]],["stale","current","current"])


if __name__=="__main__":
    unittest.main()
