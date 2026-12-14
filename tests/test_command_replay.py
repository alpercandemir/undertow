"""Checkout command and report, using committed projects and a reviewed config."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from fixtures import GitReviewTest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "actions/behavior-replay/command.py"
CONFIG = """version: 1
name: shipping
command: [python3, ./shipping.py, "{input}"]
cases: {below: 49, threshold: 50, above: 51}
"""


class CommandReviews(GitReviewTest):
    def review(self, config=CONFIG, *args, expected=0):
        (self.worktree / "undertow.yml").write_text(config)
        result = subprocess.run([sys.executable, "-IB", CLI, "--repo", self.worktree,
                                 "--against", "HEAD^", "--output", self.output, *args],
                                cwd=self.directory, env=self.env, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
        return result

    def shipping(self, action):
        program = "import sys\nfree = int(sys.argv[1]) >= 50\n" + action
        self.comparison({"shipping.py": program, "undertow.yml": "invalid base"},
                        {"shipping.py": program.replace(">=", ">"), "undertow.yml": "invalid head"})
        (self.worktree / "shipping.py").write_text("raise SystemExit(99)")
        self.review()
        report = self.read_report()
        self.assertEqual(report["status"], "observed_difference", report)
        self.assertEqual([case["disposition"] for case in report["cases"]],
                         ["unchanged", "confirmed_difference", "unchanged"])
        finding, = report["findings"]
        self.assertEqual(finding["case"], {"id": "threshold", "input": 50})
        self.assertEqual(finding["base"]["revision"], self.base)
        self.assertEqual(finding["head"]["revision"], self.head)
        payload = {key: value for key, value in finding.items() if key != "evidence_id"}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
        self.assertEqual(finding["evidence_id"], digest.hexdigest())
        return [finding[side]["observation"]["exit"] for side in ("base", "head")]

    def test_free_shipping_boundary(self):
        self.assertEqual(self.shipping("print('free' if free else 'paid')"),
                         [{"status": 0, "stdout": "free\n", "stderr": ""},
                          {"status": 0, "stdout": "paid\n", "stderr": ""}])

    def test_exit_code_alone_changes_at_the_boundary(self):
        self.assertEqual(self.shipping("print('shipping')\nsys.exit(0 if free else 3)"),
                         [{"status": 0, "stdout": "shipping\n", "stderr": ""},
                          {"status": 3, "stdout": "shipping\n", "stderr": ""}])

    def test_invalid_configuration_never_starts_git_or_the_program(self):
        marker = self.directory / "launched"
        git = self.directory / "git"
        git.write_text('#!/bin/sh\ntouch "' + str(marker) + '"\n')
        git.chmod(0o755)
        self.env["PATH"] = str(self.directory) + ":" + self.env["PATH"]
        result = self.review(CONFIG + "timeout_ms: -1\n", expected=2)
        self.assertFalse(marker.exists())
        self.assertIn("timeout_ms", result.stderr)
        self.assertFalse(self.output.exists())

    def test_invalid_settings_do_not_echo_private_values(self):
        result = self.review(CONFIG + "compare: {stdout: private-value}\n", expected=2)
        self.assertIn("compare.stdout", result.stderr)
        self.assertNotIn("private-value", result.stderr)

    def test_json_projection_ignores_only_named_keys_and_preserves_typed_changes(self):
        self.comparison({"shipping.py": """import sys
print('{"timestamp": 1, "nested": {"timestamp": 1}, "free": 0}')
print('base', file=sys.stderr)
"""}, {"shipping.py": """import sys
print('{"free": %s, "nested": {"timestamp": %s}, "timestamp": 2}' %
      ('false' if sys.argv[1] == '50' else '0', 2 if sys.argv[1] == '51' else 1))
print('head', file=sys.stderr)
"""})
        self.review(CONFIG + 'compare: {stdout: json, stderr: ignore, ignore_json: [timestamp]}\n')
        report = self.read_report()
        self.assertEqual(report["coverage"]["counts"], {"confirmed_difference": 2, "unchanged": 1})
        first, second = report["findings"]
        self.assertEqual(first["case"]["id"], "threshold")
        self.assertIs(type(first["base"]["observation"]["exit"]["json"]["free"]), int)
        self.assertIs(first["head"]["observation"]["exit"]["json"]["free"], False)
        self.assertEqual(second["head"]["observation"]["exit"],
                         {"status": 0, "json": {"free": 0, "nested": {"timestamp": 2}}})

    def test_flags_override_valid_file_and_third_repeat_can_reject_a_finding(self):
        marker = self.directory / "count"
        script = f"""from pathlib import Path
counter = Path({str(marker)!r})
count = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(count))
print(1 if count == 3 else 0)
"""
        self.comparison({"shipping.py": script}, {"shipping.py": "print(1)"})
        config = self.directory / "review.yml"
        config.write_text(CONFIG.replace("below: 49, threshold: 50, above: 51", "threshold: 50")
                          + 'repeats: 2\nmax_findings: 1\ntimeout_ms: 1\nenv: {REGION: hidden-value}\n')
        result = self.review("invalid", "--config", config.name, "--repeats", "3", "--timeout-ms", "1500",
                             "--max-findings", "2", expected=1)
        report = self.read_report()
        self.assertEqual(report["cases"][0]["disposition"], "unstable")
        self.assertEqual(report["repeats"], 3)
        self.assertEqual(report["max_findings"], 2)
        self.assertEqual(report["coverage"]["comparable"], 0)
        self.assertIn("unavailable", result.stdout)
        self.assertIn("Native test export is unsupported", result.stdout)
        self.assertEqual(sorted(p.name for p in self.output.iterdir()), ["report.json", "summary.md"])
        for path in self.output.iterdir():
            self.assertNotIn("hidden-value", path.read_text())

    def test_head_cannot_reuse_a_base_build_or_dirty_file(self):
        self.comparison({"build.py": """from pathlib import Path
Path('shipping.py').write_text('print(42)')
"""}, {"build.py": "# No output on head"})
        (self.worktree / "shipping.py").write_text("print(42)")
        self.review(CONFIG + "prepare: [[python3, ./build.py]]\n", expected=1)
        report = self.read_report()
        self.assertEqual(report["coverage"]["attempted"], 0)
        for case in report["cases"]:
            self.assertIn("head:", case["reason"])
            self.assertIn("snapshot", case["reason"])

    def test_ambiguous_flags_cannot_override_each_other(self):
        result = self.review(CONFIG, "--repeats", "2", "--repeats", "4", expected=2)
        self.assertIn("repeats", result.stderr)
        self.assertFalse(self.output.exists())
