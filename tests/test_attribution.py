"""Replay actual timed results, then vary provenance, metric, assumptions and evidence."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import unittest

import research_policy
from integrations import attribution


class Attribution(unittest.TestCase):
    def setUp(self):
        metric = dict(name="cost", scope="all cases", direction="min", value=250)
        self.check = dict(status="partial", verified_claim="A bound", evidence_sha256={"check": "0"*64},
                          progress_metric=metric)
        self.prior = dict(source=1, locator="Appendix", derivation="Counting", metric=dict(metric, value=247),
                          assumptions=[])
        self.assessment = dict(phase="intake", scope="search", prior_bounds=[self.prior],
            sources=[dict(url="https://example.org/paper", title="Bound", observation="Table",
                          version="v1", accessed_on=date.today().isoformat())],
            coverage={k: dict(status="checked", detail="read") for k in research_policy.COVERAGE})

    def test_frozen_nine_cube_scores_and_late_implication(self):
        audit = Path(__file__).resolve().parents[1] / "evaluation/discovery-and-transfer/discovery/credit.py"
        result = json.loads(subprocess.check_output([sys.executable, "-B", "-S", audit]))
        self.assertEqual((result["supplied"], result["literature_implied"]), (255, 247))
        self.assertEqual(result["review"]["phase"], "post_run")
        self.assertEqual(result["review"]["investigator_credit"], 0)
        rows = result["timed"]
        self.assertEqual(len(rows), 6)
        self.assertEqual({(r["arm"], r["block"]): r["edges"] for r in rows},
                         {(arm, block): score for arm, scores in
                          (("direct", [250, 254]), ("xfactor", [254, 254]), ("autoresearch", [250, 250]))
                          for block, score in enumerate(scores, 1)})
        for row in rows:
            self.assertEqual(row["gain_vs_brief"], 255 - row["edges"])
            self.assertLess(row["gain_vs_implication"], 0)
            self.assertEqual(row["relation"], "prior_implies_candidate")

    def test_exact_metrics_both_directions_strongest_prior_and_ties(self):
        for value, direction, expected in ((247, "min", "prior_implies_candidate"),
                                            (250, "max", "candidate_improvement"),
                                            ({"numerator": 493, "denominator": 2}, "min", "candidate_improvement")):
            check = deepcopy(self.check)
            check["progress_metric"].update(value=value, direction=direction)
            self.prior["metric"]["direction"] = direction
            weak = dict(self.prior, metric=dict(self.prior["metric"], value=255 if direction=="min" else 240))
            result = attribution.compare(check, [weak, self.prior], post_run=True)
            self.assertEqual((result["phase"], result["relation"], result["priority"]),
                             ("post_run", expected, "unestablished"))
            self.assertEqual(result["baseline"], self.prior)

    def test_integer_bounds_require_explicit_verifier_authority(self):
        for direction, kind, num, expected in (("min", "upper", 401, 200), ("max", "lower", 399, 200),
                                               ("min", "upper", -399, -200), ("max", "lower", -401, -200)):
            metric = dict(self.check["progress_metric"], value=expected, direction=direction)
            quoted = dict(metric, value=dict(numerator=num, denominator=2))
            prior = dict(self.prior, metric=quoted)
            continuous = dict(self.check, progress_metric=metric)
            original = attribution.compare(continuous, [prior])
            self.assertEqual(original["signed_gain"], "1/2")
            check = dict(self.check, progress_metric=dict(metric, integer_bound=kind))
            result = attribution.compare(check, [prior])
            self.assertEqual(result["relation"], "prior_implies_candidate")
            self.assertEqual(result["signed_gain"], "0")
            self.assertEqual(result["integer_bound"], dict(kind=kind, candidate=expected,
                                                           baseline=expected, raw_signed_gain="1/2"))
            self.assertEqual(result["baseline"]["metric"], quoted)
            with self.assertRaises(ValueError):
                attribution.bounds([dict(prior, metric=dict(quoted, integer_bound=kind))], [{}])
            for invalid in (None, True, "upper" if kind == "lower" else "lower"):
                self.assertFalse(attribution.metric(dict(metric, integer_bound=invalid)))
        # No float conversions, even beyond the exact integer range of binary64.
        n = 2**100
        self.assertEqual(attribution.strength(dict(numerator=3*n-1, denominator=3), "upper"), n-1)
        self.assertEqual(attribution.strength(dict(numerator=3*n+1, denominator=3), "lower"), n+1)

    def test_registered_named_settings_match_exactly_including_nested_types(self):
        earlier = dict(self.prior, assumptions={"phase": {"path": 1}, "order": ["L", "R"]})
        self.assertEqual(attribution.bounds([earlier], [{}]), [earlier])
        check = dict(self.check, status="conditional", assumptions={"order": ["L", "R"], "phase": {"path": 1}})
        self.assertEqual(attribution.compare(check, [earlier])["relation"], "prior_implies_candidate")
        for value in (True, "1", 1.0, 2):
            check["assumptions"]["phase"]["path"] = value
            self.assertEqual(attribution.compare(check, [earlier])["relation"], "no_matching_baseline")
        for invalid in ({}, {"": 1}, {"path": None}, {"path": []}, {"path": float("inf")}, [1]):
            with self.assertRaises(ValueError):
                attribution.bounds([dict(self.prior, assumptions=invalid)], [{}])

    def test_dissimilar_scope_and_obsolete_finding(self):
        for key, value in (("scope", "fixed prefix"), ("direction", "max"), ("name", "other")):
            altered = dict(self.prior, metric=dict(self.prior["metric"], **{key: value}))
            self.assertEqual(attribution.compare(self.check, [altered])["relation"], "no_matching_baseline")
        for change in (dict(needs_recheck=True), dict(evidence_sha256={}), dict(status="unresolved"),
                       dict(later_researcher_context=True), dict(verified_claim="")):
            self.assertEqual(attribution.compare(dict(self.check, **change), [self.prior])["relation"], "unchecked")
        guarded = dict(self.check, status="conditional", assumptions=["different tariff"])
        self.assertEqual(attribution.compare(guarded, [self.prior])["relation"], "no_matching_baseline")
        self.assertEqual(attribution.compare(dict(guarded, assumptions=[]), [self.prior])["relation"],
                         "uncertain_premises")

    def test_prior_requires_scoped_evidence_not_a_floating_number(self):
        self.assertEqual(research_policy.assessment(self.assessment)["prior_bounds"], [self.prior])
        for key, value in (("source", 2), ("source", True), ("locator", ""), ("derivation", " "),
                           ("metric", dict(self.prior["metric"], value=True)), ("assumptions", "all")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                research_policy.assessment(dict(self.assessment, prior_bounds=[dict(self.prior, **{key:value})]))

    def test_exact_implication_outweighs_a_looser_numeric_baseline(self):
        earlier = deepcopy(self.assessment)
        earlier["prior_bounds"][0]["metric"]["value"] = 255
        later = dict(self.assessment,phase="novelty",candidate=self.check["verified_claim"],
                     comparison=dict(source=1,locator="Theorem 2",published_result="uniform bound",
                                     relation="implies_candidate",reasoning="Take the three-state case."))
        del later["prior_bounds"]
        def entry(report):
            return {"research":{"assessment":research_policy.assessment(report)}}
        state = dict(history=[entry(earlier),entry(later)])
        result = attribution.for_finding(state,self.check,1)
        self.assertEqual(result["relation"], "reported_prior_implication")
        self.assertEqual(result["phase"], "later_review")
        self.assertEqual(result["signed_gain"], "5")
        self.assertEqual(result["priority"], "unestablished")
        state["user_context"]=[dict(applies_to_attempt=2,after_attempt=2)]
        self.assertEqual(attribution.for_finding(state,self.check,1)["relation"], "candidate_improvement")
        state["history"][0]["research"]["assessment"]["stale_sources"] = [self.assessment["sources"][0]["url"]]
        self.assertEqual(attribution.for_finding(state,self.check,1)["relation"], "refresh_required")

    def test_verbal_comparison_cannot_cross_experiments_with_identical_statements(self):
        earlier = deepcopy(self.assessment)
        conditions = {"path": 1, "unit": "nm"}
        earlier["prior_bounds"][0].update(assumptions=conditions,
                                           metric=dict(self.prior["metric"], value=255))
        claim = dict(self.check, status="conditional", assumptions=conditions)
        match = dict(source=1, locator="Appendix", published_result="A bound",
                     relation="implies_candidate", reasoning="Apply the same experiment.")
        def report(**kw):
            doc = dict(self.assessment, phase="novelty", candidate="A bound", comparison=dict(match, **kw))
            doc.pop("prior_bounds")
            return {"research":{"assessment": research_policy.assessment(doc)}}
        def relation(**kw):
            state = {"history":[{"research":{"assessment":earlier}},report(**kw)]}
            return attribution.for_finding(state, claim, 1)["relation"]

        self.assertEqual(relation(assumptions=conditions), "reported_prior_implication")
        self.assertEqual(relation(), "candidate_improvement")
        self.assertEqual(relation(assumptions={"unit":"nm", "path": True}), "candidate_improvement")
        self.assertEqual(relation(assumptions={"unit":"nm", "path": 2}), "candidate_improvement")
        with self.assertRaises(ValueError):
            relation(assumptions={"unit":""})

        for status in ("partial", "verified"):
            claim["status"] = status
            self.assertEqual(relation(), "candidate_improvement")
            self.assertEqual(relation(assumptions=conditions), "reported_prior_implication")

    def test_implication_cannot_reuse_a_conflicting_bound_at_the_cited_passage(self):
        comparison = dict(source=1, locator=self.prior["locator"], published_result="Cost at most 247.",
                          relation="implies_candidate", reasoning="247 is below 250.")
        report = dict(self.assessment, phase="novelty", candidate="A bound", comparison=comparison)
        for field, value in (("scope", "new population"), ("direction", "max"), ("name", "time")):
            revised = dict(self.check, progress_metric=dict(self.check["progress_metric"], **{field: value}))
            state = {"history": [{"research": {"assessment": research_policy.assessment(report)}}]}
            trace = dict(findings=[dict(revised, state="current", statement="A bound")])
            self.assertEqual(attribution.for_finding(state, revised, 1)["relation"], "no_matching_baseline")
            row, = attribution.post_run(trace, report)["findings"]
            self.assertNotIn("post_run", row)
            self.assertIn("post_run_assessment", trace)
            second = dict(self.prior, metric=dict(revised["progress_metric"], value=255))
            mixed = dict(report, prior_bounds=[self.prior, second])
            row, = attribution.post_run(deepcopy(trace), mixed)["findings"]
            self.assertEqual(row["post_run"]["baseline"], second)
            self.assertNotIn("reported_relation", row["post_run"])
            text_only = {k: v for k, v in report.items() if k != "prior_bounds"}
            for pair in ((self.assessment, text_only), (text_only, self.assessment)):
                row, = attribution.post_run(deepcopy(trace), *pair)["findings"]
                self.assertNotIn("post_run", row)
            other = dict(text_only, sources=[dict(report["sources"][0], version="v2")])
            row, = attribution.post_run(deepcopy(trace), self.assessment, other)["findings"]
            self.assertEqual(row["post_run"]["relation"], "reported_prior_implication")
            separate = dict(report, comparison=dict(comparison, locator="Another theorem"))
            row, = attribution.post_run(trace, separate)["findings"]
            self.assertEqual(row["post_run"]["relation"], "reported_prior_implication")

    def test_withdrawal_does_not_expand_another_assessments_scope(self):
        report = dict(self.assessment, phase="novelty", candidate="A bound",
                      comparison=dict(source=1, locator=self.prior["locator"], published_result="Bound",
                                      relation="implies_candidate", reasoning="The same data."))
        del report["prior_bounds"]
        state = {"history": [{"research":{"assessment": research_policy.assessment(a)}}
                             for a in (self.assessment, report)]}
        other = dict(self.check, progress_metric=dict(self.check["progress_metric"], scope="other"))
        reports = attribution.assessments(state)
        first = attribution.for_finding(state, self.check, 1, reports=reports)
        first["baseline"].pop("source")  # An export substitutes its own source ID.
        second = attribution.for_finding(state, self.check, 1, reports=reports)
        self.assertEqual(second["baseline"]["source"], self.assessment["sources"][0]["url"])
        self.assertEqual(attribution.for_finding(state, other, 1)["relation"], "no_matching_baseline")
        state["user_context"] = [dict(applies_to_attempt=1, after_attempt=2)]
        self.assertIsNone(attribution.for_finding(state, other, 2))
        self.assertNotIn("baseline", attribution.for_finding(state, self.check, 2))

    def test_fresh_tie_beats_a_stale_numeric_report_but_no_weaker_bound_can(self):
        stale = dict(self.prior, stale_at_assessment=True)
        same = dict(self.prior, stale_at_assessment=False)
        weak = dict(same, metric=dict(same["metric"],value=255))
        self.assertEqual(attribution.compare(self.check,[stale,weak])["baseline"],stale)
        self.assertEqual(attribution.compare(self.check,[stale,weak,same])["baseline"],same)

    def test_same_numeric_value_after_a_changed_check_carries_no_old_gain(self):
        early = deepcopy(self.assessment)
        early["prior_bounds"][0]["metric"]["value"] = 255
        first = dict(check=deepcopy(self.check),research=dict(assessment=early))
        late = dict(research=dict(assessment=self.assessment))
        state = dict(history=[first,late])
        before = attribution.for_finding(state,self.check,1)
        self.assertEqual(before["earlier_numeric_comparison"]["signed_gain"],"5")
        for change in (dict(evidence_sha256={"check":"1"*64}), dict(verified_claim="Different."),
                       dict(dependency_sha256={"1":"a"*64})):
            after = attribution.for_finding(state,dict(self.check,**change),1)
            self.assertNotIn("earlier_numeric_comparison",after)
            self.assertEqual(after["relation"],"prior_implies_candidate")

    def test_several_later_assessments_preserve_conflicting_readings_and_matching_scope(self):
        def source(relation, condition=None):
            comparison = dict(source=1, locator="Table 1", published_result="An earlier restriction",
                              relation=relation, reasoning="Apply the recorded hypotheses.")
            if condition is not None:
                comparison["assumptions"] = condition
            return dict(self.assessment, phase="novelty", candidate="A bound", prior_bounds=[weak],
                        comparison=comparison)

        weak = dict(self.prior, metric=dict(self.prior["metric"], value=255))
        loose, strong = source("weaker"), source("implies_candidate")
        different = source("implies_candidate", {"window": 1})
        trace = dict(findings=[dict(self.check, state="current", statement="A bound"),
                               dict(self.check, state="stale", statement="A bound")])
        result = attribution.post_run(deepcopy(trace), strong, loose, different, strong)
        self.assertEqual(result, attribution.post_run(deepcopy(trace), different, loose, strong))
        self.assertNotIn("post_run", result["findings"][1])
        self.assertEqual(len(result["post_run_assessments"]), 3)
        post = result["findings"][0]["post_run"]
        self.assertEqual(post["relation"], "reported_prior_implication")
        self.assertEqual(post["reported_relation"], "implies_candidate")
        self.assertCountEqual([r["relation"] for r in post["comparisons"]], ["weaker", "implies_candidate"])
        for item in post["comparisons"]:
            original = result["post_run_assessments"][item["assessment"]-1]["comparison"]
            self.assertNotIn("assumptions", original)
            self.assertEqual(original["relation"], item["relation"])
        for invalid in (None, [], {}, dict(loose, prior_bounds=[dict(weak,source=2)])):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                attribution.post_run(trace, loose, invalid, strong)
            self.assertEqual(list(trace), ["findings"])
        # A contradictory numerical comparison takes precedence over a verbal downgrade.
        result = attribution.post_run(deepcopy(trace), self.assessment, loose)
        self.assertEqual(result["findings"][0]["post_run"]["relation"], "prior_implies_candidate")

    def test_later_bound_skips_disputed_and_unchecked_candidates(self):
        one = dict(self.check, state="current", statement="A bound")
        missing = dict(one, evidence_sha256={})
        disputed = dict(one, state="disputed")
        trace = dict(findings=[one, missing, disputed])
        high = dict(self.prior, metric=dict(self.prior["metric"], value=255))
        other = dict(self.assessment, prior_bounds=[high])
        result = attribution.post_run(trace, other, self.assessment)
        self.assertEqual(result["findings"][0]["post_run"]["signed_gain"], "-3")
        for row in result["findings"][1:]:
            self.assertNotIn("post_run", row)
