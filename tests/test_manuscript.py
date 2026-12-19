from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "examples" / "plug-in"
STATEMENT = "The minimum total route cost from S to T is 7."
CERTIFICATE = {"cost": 7, "route": ["S", "A", "B", "T"], "labels": {"S": 0, "A": 2, "B": 3, "T": 7}}


class ManuscriptExport(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.run_dir = self.directory / "run"
        self.state = self.run_dir / "state.json"
        self.config = self.directory / "checker.json"

    def cli(self, program, *args, reply=None):
        result = subprocess.run([sys.executable, ROOT / program, *args],
                                input=json.dumps(reply) if reply is not None else None,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def start(self, *, objective=None, **settings):
        for name in ("network.json", "objective.txt", "check.py"):
            shutil.copyfile(ROUTE / name, self.directory / name)
        goal_file = self.directory / "objective.txt"
        if objective is not None:
            goal_file.write_text(objective)
        config = dict(verifier=[sys.executable, "check.py"],
                      evidence_files=["network.json", "objective.txt", "check.py"])
        self.config.write_text(json.dumps(dict(config, **settings)))
        self.cli("xfactor.py", "start", "--run", self.run_dir, "--config", self.config,
                 "--goal-file", goal_file)

    def submit(self, **fields):
        request = json.loads(self.cli("xfactor.py", "next", self.run_dir))
        response = dict(request_id=request["request_id"], claim="Unchecked claim payload",
                        strategy="Private strategy text") | fields
        self.cli("xfactor.py", "submit", self.run_dir, "-", reply=response)
        return request["request_id"]

    def export(self, *flags):
        return self.cli("integrations/manuscript.py", self.run_dir, *flags)

    def start_measurements(self, **settings):
        checker = "count_measurements.py"
        measurements = self.directory / "measurements.json"
        measurements.write_text("[1, 1, 1, 1]")
        (self.directory / checker).write_text('''import json
from pathlib import Path
import sys

request = json.load(sys.stdin)
rows = json.loads(Path("measurements.json").read_text())
valid = (request["objective"] == Path("objective.txt").read_text()
         and request["response"].get("certificate") == {"rows": len(rows)}
         and all(type(row) is int and row in (0, 1) for row in rows))
if valid:
    count = sum(rows)
    print(json.dumps({"status": "verified", "detail": f"Private checker diagnostic {count}",
                      "verified_claim": f"{count}/{len(rows)} registered measurements are positive."}))
else:
    print(json.dumps({"status": "unresolved", "detail": "The witness does not match the current measurements."}))
''')
        self.start(objective="Count positive entries in the registered binary measurements.\n",
                   verifier=[sys.executable, checker], evidence_files=[checker, "measurements.json", "objective.txt"],
                   **settings)
        return measurements

    def assessment(self, phase, sources, **fields):
        return dict(phase=phase, scope="Test registry and indexed papers", sources=sources,
                    coverage={area: {"status": "checked", "detail": "Tested within the named index."}
                              for area in ("literature", "status", "overlap")}, **fields)


    def test_prior_bound_identifies_exact_observation_even_when_url_and_version_repeat(self):
        # Two passages of the same edition describe different inequalities.
        checker = self.directory / "bound.py"
        checker.write_text(
            "import json\n"
            "print(json.dumps(dict(status='partial', detail='Test bound', "
            "verified_claim='At most 250 edges.', "
            "progress_metric=dict(name='edges', scope='binary 9-cube', direction='min', value=250))))\n")
        self.start(objective="Bound the length.", live_research=True,
                   verifier=[sys.executable, checker.name], evidence_files=[checker.name])
        paper = dict(url="https://example.org/record?id=12#data", title="Source study", version="v1",
                     accessed_on=datetime.now(timezone.utc).date().isoformat())
        sources = [dict(paper, observation="Introduces the problem."),
                   dict(paper, observation="Table D states the local cap.")]
        bound = dict(source=2, locator="Appendix D", derivation="Count face incidences.", assumptions=[],
                     metric=dict(name="edges", scope="binary 9-cube", direction="min", value=247))
        self.submit(certificate=250, research_check=self.assessment("intake", sources, prior_bounds=[bound]))
        saved = self.state.read_bytes()
        packet = json.loads(self.export())
        prior = packet["primary"]["prior_work"]
        source = {s["id"]: s for s in packet["sources"]}[prior["baseline"]["source_id"]]
        self.assertEqual(source["observation"], sources[1]["observation"])
        self.assertEqual(prior["baseline"]["source_id"],
                         packet["literature"]["intake"]["reported_bounds"][0]["source_id"])
        self.assertNotIn("?id=12", json.dumps(packet))
        self.assertEqual(saved, self.state.read_bytes())

    def test_later_search_cannot_erase_the_reason_for_a_prior_implication(self):
        self.start(live_research=True, verifier_scope="claim")
        source = dict(url="https://example.org/same-network?q=private", title="Earlier route",
                      accessed_on=datetime.now(timezone.utc).date().isoformat(),
                      version="v1", observation="Exact path and distance labels.")
        self.submit(certificate=CERTIFICATE, research_check=self.assessment("intake", [source]))
        earlier = dict(source=1, locator="Lemma 1", published_result="Minimum is seven.",
                       relation="implies_candidate", reasoning="The same graph, labels and path are given.")
        later = dict(earlier, published_result="A different graph.", relation="incomparable",
                     locator="Page 2", reasoning="The endpoints differ.")
        for citation, claim in ((source, earlier), (dict(source, version="v2"), later)):
            self.submit(novelty_review=STATEMENT, research_check=self.assessment(
                "novelty", [citation], candidate=STATEMENT, comparison=claim))
        packet = json.loads(self.export())
        prior = packet["primary"]["prior_work"]
        self.assertEqual(prior["relation"], "reported_prior_implication")
        reviewed = {r["attempt"]:r for r in packet["literature"]["exact_claim_reviews"]}
        self.assertEqual(set(reviewed), {2,3})
        key = reviewed[prior["review_attempt"]]["model_reported_comparison"]
        self.assertEqual((key["locator"], key["reasoning"]), ("Lemma 1", earlier["reasoning"]))
        self.assertNotIn("?q=private", json.dumps(packet))
        self.submit(novelty_review=STATEMENT, research_check=self.assessment(
            "novelty", [source], candidate=STATEMENT, comparison=dict(later, assumptions=["other graph"])))
        latest = json.loads(self.export("--review-attempt", "3"))["literature"]
        self.assertEqual([r["attempt"] for r in latest["exact_claim_reviews"]], [2, 3])
        self.assertEqual(latest["other_review_attempts"], [4])

    def test_retesting_a_different_experiment_moves_its_old_review_to_background(self):
        script = self.directory / "count.py"
        script.write_text("""import json
from pathlib import Path
tray, light, colors = json.loads(Path('sample').read_text())
assert colors.count('r') <= 5
print(json.dumps(dict(status='conditional', detail='Counted tiles.', verified_claim='At most 5 red tiles.',
    assumptions={'light':light}, progress_metric=dict(name='red', scope=tray, direction='min', value=5))))
""")
        sample = self.directory / "sample"
        sample.write_text('["A", "day", "rrrrbbbb"]')
        self.start(live_research=True, verifier=[sys.executable, script.name], evidence_files=[script.name, "sample"])
        paper = dict(url="https://example.org/table", title="Earlier count", version="1",
                     accessed_on=datetime.now(timezone.utc).date().isoformat(), observation="A has four.")
        self.submit(certificate=5, research_check=self.assessment("intake", [paper]))
        citation = dict(source=1, locator="Table 1", assumptions={"light":"day"})
        bound = dict(citation, derivation="Count red entries.", metric=dict(name="red", scope="A", direction="min", value=4))
        comparison = dict(citation, published_result="Four", relation="implies_candidate", reasoning="Four implies at most five.")
        claim = "At most 5 red tiles."
        self.submit(novelty_review=claim, research_check=self.assessment(
            "novelty", [paper], candidate=claim, prior_bounds=[bound], comparison=comparison))
        for tray, light in (("B", "day"), ("A", "night"), ("A", "day")):
            sample.write_text(json.dumps([tray, light, "rrrrbbbb"]))
            self.cli("research", "--retest", self.run_dir)
            packet = json.loads(self.export("--review-attempt", "2"))
            literature = packet["literature"]
            self.assertEqual(packet["primary"]["statement"], claim)
            exact = tray == "A" and light == "day"
            self.assertEqual(bool(literature["exact_claim_reviews"]), exact)
            self.assertEqual("background_assessments" in literature, not exact)
            self.assertEqual("reported_relation" in packet["primary"]["prior_work"], exact)

    def test_background_review_tracks_refresh_without_rebinding_primary(self):
        self.start(live_research=True)
        today = datetime.now(timezone.utc).date().isoformat()
        sources = [dict(url="https://records.test/earlier-theorem", title="Earlier theorem",
                        version="v1", accessed_on=today, observation="A broader result may imply this claim.")]
        wider = "Every instance satisfies this broader research statement."
        self.submit(research_check=self.assessment("intake", sources), novelty_review=wider)
        self.submit(research_check=self.assessment("novelty", sources, candidate=wider))
        self.submit(novelty_review=wider)
        default = json.loads(self.export())
        self.assertNotIn(wider, json.dumps(default))
        chosen = json.loads(self.export("--review-attempt", "2"))
        previous = chosen["literature"]["background_assessments"][0]
        self.assertEqual((previous["candidate"], previous["review_status"]), (wider, "refresh_pending"))
        self.assertEqual(chosen["primary"], default["primary"])
        self.assertEqual(chosen["literature"]["exact_claim_reviews"], [])

    def test_verified_check_and_exact_literature_binding(self):
        self.start(live_research=True, sources=["https://reader:secret@records.test/paper"])
        today = datetime.now(timezone.utc).date().isoformat()
        locations = [f"https://records.test/paper?id={number}#result" for number in (1, 2)]
        sources = [dict(url=url, title="Test record", version="v1", accessed_on=today,
                        observation="Recorded overlap applies only to the old cases.") for url in locations]
        different = "The global optimum is 7 for every network."
        self.submit(research_check=self.assessment("intake", sources), novelty_review=different)
        self.submit(research_check=self.assessment("novelty", sources, candidate=different))
        request = self.submit(certificate=CERTIFICATE, novelty_review=STATEMENT,
                              research_check=self.assessment("novelty", sources, candidate=STATEMENT))
        before = self.state.read_bytes()
        output = self.export()
        packet = json.loads(output)
        self.assertEqual(output, self.export())
        self.assertEqual(before, self.state.read_bytes())
        self.assertEqual(packet["version"], 2)
        self.assertEqual(packet["objective"], (ROUTE / "objective.txt").read_text())
        primary = packet["primary"]
        self.assertEqual(primary["role"], "primary")
        self.assertEqual(primary["scope"], "checker_statement")
        self.assertEqual(primary["statement"], STATEMENT)
        self.assertEqual(primary["record"]["request_id"], request)
        self.assertEqual(primary["certificate"], CERTIFICATE)
        self.assertEqual(set(primary["evidence_sha256"]), {"network.json", "objective.txt", "check.py"})
        reviews = packet["literature"]["exact_claim_reviews"]
        self.assertEqual([review["candidate"] for review in reviews], [STATEMENT])
        self.assertEqual(len(set(reviews[0]["source_ids"])), 2)
        self.assertEqual([source["url"] for source in packet["sources"]], ["https://records.test/paper"] * 2)
        self.assertTrue(all(source["shortened_locator"] for source in packet["sources"]))
        exact = self.export("--exact-source-locators")
        self.assertEqual([source["url"] for source in json.loads(exact)["sources"]], locations)
        for private in (different, "Unchecked claim payload", "Private strategy text", "reader:secret", str(self.directory)):
            self.assertNotIn(private, output + exact)
        self.assertEqual(packet["literature"]["other_review_attempts"], [2])
        self.assertNotIn("background_assessments", packet["literature"])
        annotated = json.loads(self.export("--review-attempt", "2"))
        self.assertEqual(annotated["primary"], primary)
        self.assertEqual(annotated["literature"]["exact_claim_reviews"], reviews)
        self.assertEqual([r["candidate"] for r in annotated["literature"]["background_assessments"]],
                         [different])
        invalid = subprocess.run([sys.executable, ROOT / "integrations/manuscript.py",
                                  self.run_dir, "--review-attempt", "1"], text=True, capture_output=True)
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("completed novelty assessment", invalid.stderr)
        self.assertEqual(before, self.state.read_bytes())
        self.assertNotIn("?id=1", output)

    def test_default_handoff_keeps_stronger_checked_witness_and_its_own_review(self):
        checker = self.directory / "cost.py"
        checker.write_text(
            "import json, sys\n"
            "value = json.load(sys.stdin)['response']['certificate']\n"
            "print(json.dumps(dict(status='partial', detail='Fixture cost', "
            "verified_claim=f'A feasible design costs {value}.', "
            "progress_metric=dict(name='cost', scope='feasible design', direction='min', value=value))))\n")
        self.start(objective="Minimize the feasible cost.", live_research=True,
                   verifier=[sys.executable, checker.name], evidence_files=[checker.name])
        source = dict(url="https://registry.test/cost", title="Test registry", version="1",
                      accessed_on=datetime.now(timezone.utc).date().isoformat(), observation="Finite catalog.")
        candidate = "A feasible design costs 2."
        self.submit(certificate=9, research_check=self.assessment("intake", [source]))
        self.submit(novelty_review=candidate)
        revised_source = dict(source, version="2", observation="The revised catalog lists a feasible cost of 2.")
        comparison = dict(source=2, locator="Table 1, second revision", relation="implies_candidate",
                          published_result="The catalog contains a cost-2 design.",
                          reasoning="The listed design satisfies the same constraints.")
        request = self.submit(certificate=2, sources=[source, revised_source],
                              research_check=self.assessment("novelty", [source, revised_source],
                                                             candidate=candidate, comparison=comparison))
        self.assertNotIn("best_comparable", json.loads(self.export()))
        self.submit(certificate=7)
        self.cli("xfactor.py", "recheck", self.run_dir, "--attempt", "3")
        packet = json.loads(self.export())
        self.assertEqual(packet["primary"]["statement"], "A feasible design costs 7.")
        review, = packet["literature"]["exact_claim_reviews"]
        match = review["model_reported_comparison"]
        self.assertEqual(match["source_id"], review["source_ids"][1])
        self.assertEqual(match["relation"], "implies_candidate")
        chosen, = [item for item in packet["sources"] if item["id"] == match["source_id"]]
        self.assertEqual(chosen["version"], "2")
        best = packet["best_comparable"]
        self.assertEqual((best["statement"], best["certificate"], best["metric"]["value"]), (candidate, 2, 2))
        self.assertEqual(best["record"], dict(path="state.json", attempt=3, request_id=request, recheck=1))
        self.assertEqual(best["evidence_status"], "current")
        review, = packet["literature"]["exact_claim_reviews"]
        self.assertEqual(review["candidate"], candidate)
        self.assertEqual(best["source_ids"], review["source_ids"])

        checker.write_text(checker.read_text() + "# changed\n")
        stale = json.loads(self.export())
        self.assertNotIn("best_comparable", stale)
        self.assertEqual(stale["literature"]["exact_claim_reviews"], [])

    def test_conditional_findings_carry_the_checker_premises_on_each_revision(self):
        premises = self.directory / "premises.json"
        initial = ["Both trajectories have zero forcing."]
        corrected = ["Both trajectories have identical forcing."]
        premises.write_text(json.dumps(initial))
        checker = self.directory / "gain.py"
        checker.write_text(
            "import json, sys\nfrom pathlib import Path\n"
            "gain = json.load(sys.stdin)['response']['certificate']\n"
            "print(json.dumps(dict(status='conditional', detail='Registered scalar servo', "
            "verified_claim=f'The difference gain is {gain}.', "
            "assumptions=json.loads(Path('premises.json').read_text()), "
            "progress_metric=dict(name='gain', scope='scalar servo', direction='min', value=gain))))\n")
        self.start(objective="Minimize the difference gain.",
                   verifier=[sys.executable, checker.name], evidence_files=[checker.name, premises.name])
        first = self.submit(certificate=1)
        self.submit(certificate=2)
        supplement = self.directory / "supplement.json"
        supplement.write_text(json.dumps(dict(request_id=first, certificate=3)))
        self.cli("xfactor.py", "check-claim", self.run_dir, "--attempt", "1",
                 "--config", self.config, "--certificate", supplement)

        original = json.loads(self.export("--prior-attempt", "1"))
        for finding in (original["primary"], original["best_comparable"], original["supplementary"][0],
                        original["prior_findings"][0]):
            self.assertEqual(finding["assumptions"], initial)
        premises.write_text(json.dumps(corrected))
        stale = json.loads(self.export())
        self.assertNotIn("best_comparable", stale)
        for finding in (stale["primary"], stale["supplementary"][0]):
            self.assertIsNone(finding["statement"])
            self.assertNotIn("assumptions", finding)
        self.cli("xfactor.py", "recheck", self.run_dir)
        current = json.loads(self.export())
        self.assertEqual(current["primary"]["statement"], original["primary"]["statement"])
        self.assertEqual(current["primary"]["assumptions"], corrected)
        historical, = current["primary_revisions"]
        self.assertEqual(historical["assumptions"], initial)
        self.assertIn("assumptions", historical["changed_fields"])
        self.assertNotIn("certificate", historical)

    def test_registered_input_drift_and_removal_withdraw_the_checked_statement(self):
        self.start()
        self.submit(certificate=CERTIFICATE)
        self.assertEqual(json.loads(self.export())["primary"]["scope"], "checker_statement")
        input_path = self.directory / "network.json"
        input_path.write_bytes(input_path.read_bytes() + b"\n")
        for remove in (False, True):
            if remove:
                input_path.unlink()
            output = self.export()
            primary = json.loads(output)["primary"]
            self.assertEqual(primary["scope"], "unresolved")
            self.assertEqual(primary["evidence_status"], "needs_recheck")
            self.assertEqual(primary["evidence_sha256"], {})
            self.assertNotIn(STATEMENT, output)
            self.assertNotIn("certificate", primary)

    def test_latest_submission_keeps_its_recheck_locator_after_an_earlier_recheck(self):
        self.start_measurements(verifier_scope="claim")
        self.submit(certificate={"rows": 5})
        latest_request = self.submit(certificate={"rows": 4})
        self.cli("xfactor.py", "recheck", self.run_dir)
        self.cli("xfactor.py", "recheck", self.run_dir, "--attempt", "1")
        primary = json.loads(self.export())["primary"]
        self.assertEqual(primary["record"]["request_id"], latest_request)
        self.assertEqual((primary["record"]["attempt"], primary["record"]["recheck"]), (2, 1))
        self.assertEqual(primary["statement"], "4/4 registered measurements are positive.")

    def test_same_candidate_revision_carries_the_previous_checker_statement(self):
        measurements = self.start_measurements()
        request = self.submit(certificate={"rows": 4})
        original = json.loads(self.export())["primary"]
        self.cli("xfactor.py", "recheck", self.run_dir)
        self.assertNotIn("primary_revisions", json.loads(self.export()))

        measurements.write_text("[1, 1, 1, 0]")
        stale = json.loads(self.export())
        self.assertIsNone(stale["primary"]["statement"])
        self.assertNotIn("primary_revisions", stale)
        self.cli("xfactor.py", "recheck", self.run_dir)
        self.cli("xfactor.py", "recheck", self.run_dir)

        before = self.state.read_bytes()
        output = self.export()
        packet = json.loads(output)
        self.assertEqual(packet["primary"]["statement"], "3/4 registered measurements are positive.")
        self.assertEqual(packet["primary"]["record"], dict(original["record"], recheck=3))
        previous, = packet["primary_revisions"]
        self.assertEqual(previous["statement"], "4/4 registered measurements are positive.")
        self.assertEqual(previous["record"], dict(path="state.json", attempt=1, recheck=1,
                                                 request_id=request))
        self.assertEqual(previous["evidence_status"], "historical")
        self.assertEqual(previous["evidence_sha256"], original["evidence_sha256"])
        self.assertEqual(previous["checker_status"], "verified")
        self.assertCountEqual(previous["changed_fields"], ["verified_claim", "evidence_sha256"])
        self.assertNotEqual(previous["evidence_sha256"], packet["primary"]["evidence_sha256"])
        for private in ("Private checker diagnostic 4", "Private strategy text", "Unchecked claim payload"):
            self.assertNotIn(private, output)
        self.assertNotIn("certificate", previous)
        self.assertEqual(self.export(), output)
        self.assertEqual(self.state.read_bytes(), before)

        measurements.write_text("[1, 1, 1, 0]\n")
        self.cli("xfactor.py", "recheck", self.run_dir)
        revalidated = json.loads(self.export())
        self.assertEqual(revalidated["primary_revisions"], [previous])
        self.assertEqual(revalidated["primary"]["statement"], packet["primary"]["statement"])
        self.assertNotEqual(revalidated["primary"]["evidence_sha256"], packet["primary"]["evidence_sha256"])

    def test_prior_distinct_candidate_is_historical_and_requires_selection(self):
        measurements = self.start_measurements(verifier_scope="claim")
        request = self.submit(certificate={"rows": 4})
        measurements.write_text("[1, 0, 1, 0, 0]")
        self.cli("xfactor.py", "recheck", self.run_dir)
        rejected = json.loads(self.export())
        self.assertIsNone(rejected["primary"]["statement"])
        self.assertEqual(rejected["primary_revisions"][0]["evidence_status"], "historical")
        self.submit(certificate={"rows": 5})
        ordinary = self.export()
        selected = json.loads(self.export("--prior-attempt", "1"))
        self.assertNotIn("4/4", ordinary)
        self.assertNotIn("primary_revisions", selected)
        previous, = selected["prior_findings"]
        self.assertEqual(previous["record"], dict(path="state.json", attempt=1, request_id=request))
        self.assertEqual(previous["statement"], "4/4 registered measurements are positive.")
        self.assertEqual(previous["evidence_status"], "historical")
        self.assertEqual(previous["verifier_scope"], "claim")
        self.assertEqual(previous["later_check"],
                         dict(checker_status="unresolved", record=dict(previous["record"], recheck=1),
                              evidence_sha256=rejected["primary"]["evidence_sha256"]))
        self.assertNotIn("changed_fields", previous)
        self.assertEqual(selected["primary"], json.loads(ordinary)["primary"])

    def test_supplementary_receipt_cannot_close_the_original_objective(self):
        self.start()
        request_id = self.submit()
        proof = self.directory / "proof.json"
        proof.write_text(json.dumps(dict(request_id=request_id, certificate=CERTIFICATE)))
        receipt = json.loads(self.cli("xfactor.py", "check-claim", self.run_dir, "--attempt", "1",
                                      "--config", self.config, "--certificate", proof))
        packet = json.loads(self.export())
        self.assertEqual(packet["primary"]["scope"], "unresolved")
        scoped, = packet["supplementary"]
        self.assertEqual(scoped["role"], "supplementary")
        self.assertEqual(scoped["scope"], "scoped_claim")
        self.assertEqual(scoped["statement"], STATEMENT)
        receipt_path = Path(receipt["source"]).resolve().relative_to(self.run_dir.resolve())
        self.assertEqual(scoped["record"]["path"], receipt_path.as_posix())
        (self.directory / "network.json").unlink()
        scoped, = json.loads(self.export())["supplementary"]
        self.assertEqual(scoped["scope"], "unresolved")
        self.assertEqual(scoped["evidence_status"], "needs_recheck")
        self.assertIsNone(scoped["statement"])
        (self.run_dir / receipt_path).unlink()
        self.assertEqual(json.loads(self.export())["supplementary"], [])

    def test_misbound_supplementary_certificate_is_withdrawn_until_rechecked(self):
        self.start()
        request_id = self.submit()
        proof = self.directory / "proof.json"
        proof.write_text(json.dumps(dict(request_id=request_id, certificate=CERTIFICATE)))
        cmd = ("check-claim", self.run_dir, "--attempt", "1", "--config", self.config, "--certificate", proof)
        receipt = json.loads(self.cli("xfactor.py", *cmd))
        path = Path(receipt.pop("source"))
        receipt["response"]["certificate"]["cost"] = 6
        path.write_text(json.dumps(receipt))
        draft = self.directory / "draft.md"
        draft.write_text("The optimum in the registered fixture is 6.\n")

        for command in (("integrations/manuscript.py", self.run_dir),
                        ("integrations/passes.py", "review", self.run_dir, "--claim", path.stem, "--draft", draft)):
            with self.subTest(command=command):
                result = subprocess.run([sys.executable, ROOT / command[0], *command[1:]],
                                        text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("receipt ID does not match its contents", result.stderr)
        for command in ("next", "status"):
            packet = json.loads(self.cli("xfactor.py", command, self.run_dir))
            self.assertEqual(packet["supplementary_checks"]["recent"], [])
        self.assertNotIn(STATEMENT, self.cli("xfactor.py", "report", self.run_dir))

        repaired = json.loads(self.cli("xfactor.py", *cmd))
        self.assertEqual(Path(repaired["source"]), path)
        scoped, = json.loads(self.export())["supplementary"]
        self.assertEqual((scoped["statement"], scoped["certificate"]), (STATEMENT, CERTIFICATE))
        self.assertEqual(scoped["evidence_status"], "current")

    def test_primary_statement_covers_one_requirement_of_a_broader_objective(self):
        objective = "Certify the shortest route and reproduce the benchmark timing from the source."
        benchmark = "Independently reproduce the source timing."
        reported_result = "The source benchmark takes exactly 21 milliseconds."
        brief = dict(statement=objective, success_criteria=["Certify the shortest route.", benchmark])
        checker_name = "route_only.py"
        (self.directory / checker_name).write_text('''import json
from pathlib import Path
import sys
from check import OBJECTIVE, verify

packet = json.load(sys.stdin)
assert packet["objective"] == Path("objective.txt").read_text()
packet["objective"] = OBJECTIVE
print(json.dumps(verify(packet, json.loads(Path("network.json").read_text()))))
''')
        self.start(objective=objective, brief=brief, verifier=[sys.executable, checker_name],
                   evidence_files=[checker_name, "check.py", "network.json", "objective.txt"])
        self.cli("xfactor.py", "next", self.run_dir)
        pending = json.loads(self.export())
        self.assertEqual(pending["primary"]["scope"], "unresolved")
        self.assertEqual(pending["supplementary"], [])
        self.submit(certificate=CERTIFICATE, claim=f"{STATEMENT} {reported_result}")
        output = self.export()
        packet = json.loads(output)
        primary = packet["primary"]
        self.assertEqual(packet["objective"], objective)
        self.assertIn(benchmark, packet["question_scope"]["success_criteria"])
        self.assertEqual((primary["role"], primary["scope"]), ("primary", "checker_statement"))
        self.assertEqual(primary["checker_status"], "verified")
        self.assertEqual(primary["statement"], STATEMENT)
        self.assertEqual(packet["supplementary"], [])
        self.assertNotIn(reported_result, output)

    def test_legacy_verdict_does_not_promote_an_unsupported_candidate_or_priority(self):
        self.start(evidence_files=[])
        self.assertEqual(json.loads(self.export())["primary"]["scope"], "unresolved")
        self.submit(certificate=CERTIFICATE)
        state = json.loads(self.state.read_text())
        state["history"][-1]["check"].pop("verified_claim")
        state["history"][-1].pop("origin")
        self.state.write_text(json.dumps(state))
        packet = json.loads(self.export())
        primary = packet["primary"]
        self.assertEqual(primary["checker_status"], "verified")
        self.assertEqual(primary["scope"], "unresolved")
        self.assertEqual(primary["evidence_status"], "unregistered")
        self.assertIsNone(primary["statement"])
        self.assertEqual(packet["literature"]["exact_claim_reviews"], [])
        self.assertNotIn("certificate", primary)

    def test_source_objective_keeps_the_intake_record_and_redirect(self):
        requested = "https://records.test/collection?id=7#claim"
        opened = "https://records.test/paper?version=2#claim"
        self.cli("research", requested, "--run", self.run_dir, "--native")
        sources = [dict(url=opened, title="Test paper", version="v2",
                        accessed_on=datetime.now(timezone.utc).date().isoformat(),
                        observation="The paper studies the three-node case.")]
        self.submit(research_check=self.assessment("intake", sources, objective_source=dict(
            requested_url=requested, url=opened, status="opened", detail="Redirected to version 2.")))
        packet = json.loads(self.export("--exact-source-locators"))
        self.assertEqual(packet["objective"], requested)
        assigned = packet["literature"]["intake"]["objective_source"]
        self.assertEqual(assigned["status"], "opened")
        self.assertEqual(assigned["detail"], "Redirected to version 2.")
        self.assertEqual(packet["sources"][0]["id"], assigned["source_id"])
        self.assertEqual(packet["sources"][0]["url"], opened)


if __name__ == "__main__":
    unittest.main()
