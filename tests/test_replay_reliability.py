"""Cross-check the branch CLI and composite Action against disposable Git histories."""

import html
import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap

from fixtures import ACTION, GitReviewTest


REPLAY = ACTION.parent / "behavior-replay"
BASE = """def quote(value):
    if value is None:
        return object()
    if value < 0:
        raise ValueError
    return 0 if value else None
"""
MIXED = {"opaque": None, "stock": 1, "control": 0, "invalid": -1}
HEAD = BASE.replace("ValueError", "TypeError").replace("0 if", "False if")


class ReplayReliabilityTests(GitReviewTest):
    def branch(self, cases, before=BASE, after=HEAD):
        self.base = self.commit({"checkout.py": before}, "Base")
        self.git("switch", "-qc", "topic")
        self.head = self.commit({"checkout.py": after}, "Head")
        self.write_probe(cases)

    def write_probe(self, cases):
        self.probe = self.directory / "probe.py"
        self.probe.write_text(f"from checkout import quote\nCASES = {cases!r}\n\n"
                              "def probe(value):\n    return quote(value)\n")

    def review(self, answers, exit_code=0):
        run = subprocess.run(
            [sys.executable, "-IB", REPLAY / "review.py", "--repo", self.worktree, "--against", "main",
             "--probe", self.probe, "--probe-module", "checkout", "--output", self.output,
             "--max-findings", "2", "--expect", "ask"],
            input=answers, text=True, capture_output=True, env=self.env, timeout=30)
        self.assertEqual(run.returncode, exit_code, run.stdout + run.stderr)
        self.console = run.stdout
        self.summary = html.unescape((self.output / "replay/summary.md").read_text())
        self.report = json.loads((self.output / "replay/report.json").read_bytes())
        self.assertEqual((self.report["base"]["sha"], self.report["head"]["sha"]), (self.base, self.head))

    def assert_displayed(self, *fragments):
        for text in self.console, self.summary:
            for fragment in fragments:
                self.assertIn(fragment, text)

    def test_partial_review_verifies_the_selected_exception(self):
        self.branch(MIXED)
        self.review("2\nhead\n")
        self.assertEqual(self.report["status"], "observed_difference")
        self.assertEqual(self.report["coverage"], {
            "planned": 4, "attempted": 4, "comparable": 3, "percentage": 75,
            "counts": {"unsupported": 1, "confirmed_difference": 2, "unchanged": 1},
        })
        first, selected = self.report["findings"]
        self.assertEqual((first["case"], selected["case"]), ("stock", "invalid"))
        self.assertIs(type(first["base"]["returned"]), int)
        self.assertEqual(first["base"]["returned"], 0)
        self.assertIs(first["head"]["returned"], False)
        self.assertEqual((selected["base"], selected["head"]), ({"raised": "ValueError"}, {"raised": "TypeError"}))
        self.assert_displayed("Behavior difference observed.", "Partial coverage · 3 of 4 attempted cases comparable (75%)",
                              "opaque · unsupported", "control · unchanged", "probe(1)", "probe(-1)",
                              '{"returned": 0}', '{"returned": false}', "ValueError", "TypeError",
                              first["evidence_id"], selected["evidence_id"])
        self.assertIn("Selected probe(-1) · " + selected["evidence_id"], self.console)
        self.assertIn("pytest: base fail · head pass", self.console)
        record = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(record, {"base_sha": self.base, "head_sha": self.head, "evidence_id": selected["evidence_id"],
                                  "expect": "head", "verified": True, "base": "fail", "head": "pass"})
        test = (self.output / "test_undertow_regression.py").read_text()
        self.assertIn("probe(-1)", test)
        self.assertIn("expected = {'raised': 'TypeError'}", test)
        self.assertNotIn("probe(1)", test)

    def assert_replay_only(self):
        self.assertEqual({path.name for path in self.output.iterdir()}, {"replay"})

    def test_same_control_distinguishes_complete_from_partial_coverage(self):
        self.branch({"control": 0})
        for name, cases, count, label in (
                ("complete", {"control": 0}, 1, "Complete coverage · 1 of 1 attempted cases comparable (100%)"),
                ("partial", {"control": 0, "opaque": None}, 2, "Partial coverage · 1 of 2 attempted cases comparable (50%)")):
            with self.subTest(name=name):
                self.output = self.directory / name
                self.write_probe(cases)
                self.review("base\n")
                self.assertEqual(self.report["status"], "no_observed_difference")
                self.assertEqual(self.report["findings"], [])
                coverage = self.report["coverage"]
                self.assertEqual((coverage["comparable"], coverage["attempted"], coverage["planned"]), (1, count, count))
                self.assert_displayed("No difference observed for the compared inputs.", label, "control · unchanged")
                self.assert_replay_only()

    def test_unsupported_only_is_unavailable_despite_an_attempt(self):
        self.branch({"opaque": None})
        self.review("base\n", exit_code=1)
        self.assertEqual(self.report["status"], "unavailable")
        self.assertEqual(self.report["coverage"], {
            "planned": 1, "attempted": 1, "comparable": 0, "percentage": 0, "counts": {"unsupported": 1},
        })
        self.assert_displayed("Comparison unavailable.", "0 of 1 attempted cases comparable (0%)", "opaque · unsupported")
        self.assert_replay_only()

    def test_batch_timeout_is_unavailable_without_a_percentage(self):
        self.branch({"slow": 1}, before="import time\ndef quote(value): time.sleep(60)\n")
        self.review("head\n", exit_code=1)
        self.assertEqual(self.report["status"], "unavailable")
        self.assertEqual(self.report["coverage"], {
            "planned": 1, "attempted": 0, "comparable": 0, "percentage": None, "counts": {"unavailable": 1},
        })
        self.assert_displayed("Comparison unavailable.", "Coverage unavailable · 0 attempted cases · 1 planned",
                              "slow · unavailable", "base", "time limit")
        self.assert_replay_only()

    def test_skip_after_selection_keeps_the_complete_report(self):
        self.branch({"stock": 1, "invalid": -1})
        self.review("2\nskip\n")
        self.assertEqual(self.report["status"], "observed_difference")
        self.assert_displayed("Behavior difference observed.", "Complete coverage", "2 confirmed differences")
        self.assertIn("Selected probe(-1) · " + self.report["findings"][1]["evidence_id"], self.console)
        self.assert_replay_only()

    def test_state_dependent_difference_leaves_an_unavailable_review(self):
        before = """from pathlib import Path
def quote(value):
    marker = Path("marker")
    if value == 0:
        marker.touch()
        return None
    return 1 if marker.exists() else None
"""
        self.branch({"setup": 0, "later": 1}, before, before.replace("return 1", "return 2"))
        self.review("head\n", exit_code=1)
        self.assertEqual(self.report["status"], "unavailable")
        self.assertEqual(self.report["findings"], [])
        self.assertEqual(self.report["coverage"]["counts"], {"unchanged": 1, "unconfirmed": 1})
        self.assert_displayed("Comparison unavailable.", "Partial coverage", "later · unconfirmed",
                              "did not reproduce with the input alone")
        self.assert_replay_only()

    def test_unrelated_assertion_cannot_verify_a_confirmed_difference(self):
        after = """import sys
def quote(value):
    if "pytest" in sys.modules:
        raise AssertionError("unrelated failure")
    return False
"""
        self.branch({"stock": 1}, after=after)
        self.review("base\n", exit_code=1)
        self.assertEqual(self.report["status"], "observed_difference")
        self.assert_displayed("Behavior difference observed.", "Complete coverage", "stock · confirmed difference")
        self.assertIn("pytest: base pass · head unavailable", self.console)
        record = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(record["evidence_id"], self.report["findings"][0]["evidence_id"])
        self.assertEqual((record["expect"], record["base"], record["head"]), ("base", "pass", "unavailable"))
        self.assertIs(record["verified"], False)
        self.assertIn("1 passed", (self.output / "pytest-base.log").read_text())
        self.assertIn("AssertionError: unrelated failure", (self.output / "pytest-head.log").read_text())
        self.assertFalse((self.output / "test_undertow_regression.py").exists())

    def test_base_choice_verifies_the_numeric_zero_on_the_same_partial_review(self):
        self.branch(MIXED)
        self.review("1\nbase\n")
        first = self.report["findings"][0]
        self.assertIn("Selected probe(1) · " + first["evidence_id"], self.console)
        self.assertIn("pytest: base pass · head fail", self.console)
        self.assert_displayed("Partial coverage", "probe(1)", '{"returned": 0}', '{"returned": false}')
        record = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(record, {"base_sha": self.base, "head_sha": self.head, "evidence_id": first["evidence_id"],
                                  "expect": "base", "verified": True, "base": "pass", "head": "fail"})
        test = (self.output / "test_undertow_regression.py").read_text()
        self.assertIn("expected = 0", test)
        self.assertIn("probe(1)", test)
        self.assertNotIn("probe(-1)", test)

    def run_action(self, action_path=REPLAY):
        # Execute the actual composite step with local runner files, without uploading anything.
        manifest = (REPLAY / "action.yml").read_text()
        script = manifest.split("      run: |\n", 1)[1].split("\n    - name:", 1)[0]
        output = self.directory / "outputs"
        summary = self.directory / "summary"
        env = dict(self.env, PATH=str(Path(sys.executable).parent) + os.pathsep + self.env["PATH"],
                   GITHUB_ACTION_PATH=str(action_path), GITHUB_OUTPUT=str(output),
                   GITHUB_STEP_SUMMARY=str(summary), RUNNER_TEMP=str(self.directory),
                   REPLAY_REPO=str(self.worktree), REPLAY_BASE=self.base, REPLAY_HEAD=self.head,
                   REPLAY_PROBE=str(self.probe), REPLAY_PROBE_MODULES="checkout")
        output.write_text("")
        summary.write_text("")
        run = subprocess.run(["bash", "-eo", "pipefail", "-c", textwrap.dedent(script)],
                             env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("value: ${{ steps.replay.outputs.status }}", manifest)
        self.assertIn("if: ${{ steps.replay.outputs.directory != '' }}", manifest)
        self.assertIn("path: ${{ steps.replay.outputs.directory }}", manifest)
        return dict(line.split("=", 1) for line in output.read_text().splitlines()), summary.read_text()

    def test_successful_action_step_exposes_replay_status_and_complete_pair(self):
        self.branch({"stock": 1})
        for case, value, status, label in (
                ("stock", 1, "observed_difference", "Behavior difference observed."),
                ("control", 0, "no_observed_difference", "No difference observed for the compared inputs."),
                ("opaque", None, "unavailable", "Comparison unavailable.")):
            with self.subTest(status=status):
                self.write_probe({case: value})
                outputs, summary = self.run_action()
                self.assertEqual(outputs["status"], status)
                directory = Path(outputs["directory"])
                report = json.loads((directory / "report.json").read_bytes())
                self.assertEqual(report["status"], status)
                self.assertEqual(summary, (directory / "summary.md").read_text())
                self.assertIn(label, summary)
                self.assertIn(case, summary)
                if status == "observed_difference":
                    self.assertIn(report["findings"][0]["evidence_id"], summary)

    def test_action_with_incomplete_pair_reports_unavailable_and_omits_artifact(self):
        self.branch({"stock": 1})
        # Simulate a lost file between successful discovery and publication.
        for missing in "summary.md", "report.json":
            with self.subTest(missing=missing):
                (self.directory / "discover.py").write_text(f"""from pathlib import Path
import subprocess
import sys
subprocess.run([sys.executable, "-IB", {str(REPLAY / "discover.py")!r}, *sys.argv[1:]], check=True)
directory = Path(sys.argv[sys.argv.index("--output") + 1])
(directory / {missing!r}).unlink()
""")
                outputs, summary = self.run_action(self.directory)
                self.assertIn("Comparison unavailable.", summary)
                self.assertEqual(outputs, {"status": "unavailable"})
