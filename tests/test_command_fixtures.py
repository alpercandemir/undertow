"""Run the same public comparison across interpreted and compiled programs."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from fixtures import GitReviewTest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/command-replay"


class ShippingFixtures(GitReviewTest):
    def check_shipping(self, ecosystem, filename):
        fixture = EXAMPLES / ecosystem
        source = (fixture / filename).read_text()
        config = (fixture / "undertow.yml").read_text()
        self.comparison({filename: source, "undertow.yml": config}, {filename: source.replace(">= 50", "> 50")})
        # An existing build in the developer checkout must never be used or replaced.
        binary = self.worktree / "shipping"
        binary.write_text("stale")
        result = subprocess.run([sys.executable, "-IB", ROOT / "actions/behavior-replay/command.py",
                                 "--repo", self.worktree, "--against", "HEAD^", "--output", self.output],
                                capture_output=True, text=True, timeout=60, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = self.read_report()
        self.assertEqual((report["base"], report["head"]), (self.base, self.head))
        self.assertEqual([case["disposition"] for case in report["cases"]],
                         ["unchanged", "confirmed_difference", "unchanged"])
        finding, = report["findings"]
        self.assertEqual(finding["case"], {"id": "threshold", "input": 50})
        self.assertEqual(finding["base"]["observation"]["exit"]["stdout"], "free\n")
        self.assertEqual(finding["head"]["observation"]["exit"]["stdout"], "paid\n")
        self.assertEqual(report["cases"][1]["evidence_id"], finding["evidence_id"])
        self.assertEqual(result.stdout, (self.output / "summary.md").read_text())
        self.assertIn(finding["evidence_id"], result.stdout)
        self.assertEqual(binary.read_text(), "stale")

    def test_python(self):
        self.check_shipping("python", "shipping.py")

    @unittest.skipUnless(shutil.which("node"), "optional Node.js runtime")
    def test_node(self):
        self.check_shipping("node", "shipping.js")

    @unittest.skipUnless(shutil.which("cc"), "optional C compiler")
    def test_c(self):
        self.check_shipping("c", "shipping.c")
