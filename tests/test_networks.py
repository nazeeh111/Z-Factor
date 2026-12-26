"""Exercise the public problem, certificate and handoff interfaces without a model."""
from collections import Counter
import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/networks"
RESEARCH = ROOT / "research"
check = run_path(str(EXAMPLE / "check.py"))["check"]
replay = run_path(str(EXAMPLE / "replay.py"))
candidates = replay["candidates"]


def distances(witness):
    """Independent all-pairs calculation using Floyd–Warshall."""
    n = witness["nodes"]
    matrix = [[0 if i == j else n for j in range(n)] for i in range(n)]
    for u, v in witness["edges"]:
        matrix[u][v] = matrix[v][u] = 1
    for k in range(n):
        for row in matrix:
            for j in range(n):
                row[j] = min(row[j], row[k] + matrix[k][j])
    return Counter(d for i, row in enumerate(matrix) for d in row[:i])


class Networks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lab = Path(tmp.name)

    def call(self, *args, ok=True, data=None):
        result = subprocess.run([sys.executable, "-IBS", RESEARCH, *args], cwd=self.lab, input=data,
                                capture_output=True, text=True, timeout=240)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout if ok else result.stderr

    def test_check_all_pairs_and_exact_scope(self):
        _, valid, miss = list(candidates("open"))
        goal = (EXAMPLE / "open/objective.txt").read_text()
        self.assertEqual(distances(valid[2]), {1: 82, 2: 243, 3: 495})
        self.assertEqual(distances(miss[2]), {1: 84, 2: 246, 3: 525, 4: 6})
        self.assertEqual(check(goal, valid[2])["status"], "partial")
        with self.assertRaisesRegex(ValueError, "6 of 861"):
            check(goal, miss[2])
        with self.assertRaises(ValueError):
            check(goal + "Allow directed edges.", valid[2])
        for bad in [None, {"moore": 52}, {"moore": 53.0}, {"nodes": True, "edges": []},
                    {"nodes": 2, "edges": [[1, 1]]}, {"nodes": 2, "edges": [[0, 1], [1, 0]]},
                    {"nodes": 2, "edges": [[0, True]]}, {"nodes": 2, "edges": []},
                    {"nodes": 6, "edges": [[0, i] for i in range(1, 6)]}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check(goal, bad)
        source = ROOT / "evaluation/frontiers/limits/engineering/ports.txt"
        if source.is_file():
            self.assertEqual(source.read_bytes(), (EXAMPLE / "open/ports.txt").read_bytes())

    def test_all_two_link_insertions_are_distinct_and_the_minimum_is_unique(self):
        original = [list(map(int, row.split())) for row in (EXAMPLE / "open/ports.txt").read_text().splitlines()]
        keys, scores = set(), Counter()
        links = frozenset(map(tuple, original))
        for misses, i, j, trial in replay["insertions"](original):
            removed = links.difference(map(tuple, trial))
            self.assertEqual(removed, {tuple(original[i]), tuple(original[j])})
            keys.add(removed)
            scores[misses] += 1
        # Each vertex belongs to six intersecting edge pairs.
        self.assertEqual(len(keys), 82 * 81 // 2 - 41 * 6)
        self.assertEqual(sum(scores.values()), len(keys))
        self.assertEqual((min(scores), scores[6]), (6, 1))
        page = self.call("--demo", "networks", "--html")
        payload = json.loads(page.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(payload["edges"], original)
        self.assertEqual(Counter(value for i, j, value in payload["edits"]), scores)
        a, b, n = payload["edits"][0]
        self.assertEqual((original[a], original[b], n), ([6, 12], [16, 20], 6))

    def test_standalone_demo_preserves_the_open_case_and_recovers_both_sides(self):
        run = self.lab / "O'Brien network"
        output = self.call("--demo", "networks", "--run", run)
        self.assertIn("10 nodes and 15 links pass all 45", output)
        self.assertIn("3,075 two-link insertions", output)
        self.assertIn("6 of 861 pairs", output)
        self.assertIn("41 to 47", output)
        self.assertNotIn("41 to 50", output)
        saved = (run / "state.json").read_bytes()
        summary = json.loads(self.call("--progress", run))
        self.assertEqual((summary["status"], summary["completed_rounds"]), ("active", 3))
        bounds = summary["best_checked"]["bounds"]
        self.assertEqual(bounds["gap"], 12)
        for side, n in [("lower", 41), ("upper", 53)]:
            receipt = json.loads(self.call("--progress", run, "--attempt", str(bounds[side]["attempt"])))
            self.assertEqual(receipt["evidence_status"], "current")
            self.assertEqual(receipt["effective_check"]["progress_metric"]["value"], n)
        packet = json.loads(self.call("--resume", run))
        self.assertEqual(packet["checked_progress"]["bounds"], bounds)
        self.assertEqual(packet["request_id"], json.loads(saved)["pending"]["request_id"])
        note = self.call("--handoff", run)
        self.assertIn("0 and 41 need 4 hops", note)
        self.assertIn("Lower bound 41 (attempt 2), upper bound 53 (attempt 1)", note)
        self.assertIn("new directory", self.call("--demo", "networks", "--run", run, ok=False))
        self.assertEqual(saved, (run / "state.json").read_bytes())

    def test_problem_directory_and_native_reply(self):
        run = self.lab / "run"
        problem = EXAMPLE / "solved"
        bad = self.lab / "not an object"
        bad.mkdir()
        (bad / "objective.txt").write_text("Example")
        (bad / "project.json").write_text("[]")
        for extra in [["--problem", self.lab], ["--problem", bad], ["--problem", problem, "--config", problem / "project.json"]]:
            self.call("--native", "--run", run, *extra, ok=False)
            self.assertFalse(run.exists())
        packet = json.loads(self.call("--native", "--problem", problem, "--run", run))
        self.assertEqual(packet["objective"].encode(), (problem / "objective.txt").read_bytes())
        strategy, claim, certificate = list(candidates("solved"))[-1]
        self.assertEqual(distances(certificate), {1: 15, 2: 30})
        reply = dict(strategy=strategy, claim=claim, certificate=certificate, request_id=packet["request_id"])
        result = json.loads(self.call("--submit", run, "-", data=json.dumps(reply)))
        self.assertEqual(result["status"], "verified")
        self.assertIn("optimal", result["latest"]["verified_claim"])
