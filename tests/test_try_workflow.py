"""Run the steps of the pull request workflow as GitHub would, on a merge commit."""

import os
from pathlib import Path
import shlex
import subprocess
import sys
import tomllib

import yaml

from trial_project import ROOT, TrialProject

WORKFLOW = ROOT / "docs/examples/undertow-try.yml"
SHOP = "def fee(amount):\n    return 0 if amount >= 100 else 5\n"
TEST = "from shop import fee\n\n\ndef test_fee():\n    assert fee(100) in (0, 5)\n"


class PullRequestWorkflow(TrialProject):
    def setUp(self):
        super().setUp()
        self.workflow = yaml.safe_load(WORKFLOW.read_text())
        self.job, = self.workflow["jobs"].values()
        self.runner = self.work / "runner"
        self.runner.mkdir()
        self.env.update(RUNNER_TEMP=str(self.runner), GITHUB_STEP_SUMMARY=str(self.runner / "summary.md"))

    def tool(self, name, script):
        """Stand in for a tool that would download packages."""
        path = self.work / "bin" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!/bin/sh\n{script}\n")
        path.chmod(0o755)
        self.env["PATH"] = os.pathsep.join(dict.fromkeys((str(path.parent), *self.env["PATH"].split(os.pathsep))))

    def merge(self, change):
        """Leave the checkout that GitHub makes, with the base as first parent."""
        self.git("checkout", "--quiet", "-b", "change")
        self.commit(change)
        self.git("checkout", "--quiet", "main")
        self.commit({"README.md": "Later work on the base.\n"})
        self.git("merge", "--quiet", "--no-ff", "-m", "Merge", "change")

    def run_job(self, install="exit 0"):
        self.tool("pipx", "exit 0")
        self.tool("uv", install)
        python = shlex.quote(sys.executable)
        self.tool("uvx", 'while [ "$1" != undertow ]; do shift; done; shift\n'
                         f"exec {python} -c 'from undertow.cli import main; raise SystemExit(main())' \"$@\"")
        status = "success"
        for step in self.job["steps"]:
            if "run" not in step or (status == "failure" and step.get("if") != "always()"):
                continue
            shell = ["bash", "--noprofile", "--norc", "-eo", "pipefail"] if step.get("shell") == "bash" else ["bash", "-e"]
            script = step["run"].replace("${{ job.status }}", status)
            self.assertNotIn("${{", script)
            run = subprocess.run([*shell, "-c", script], cwd=self.repo, env=self.env, text=True, capture_output=True,
                                 timeout=120)
            if run.returncode:
                status = "failure"
        return status, (self.runner / "summary.md").read_text()

    def test_a_difference_passes_and_shows_both_results(self):
        self.commit({"shop.py": SHOP, "test_shop.py": TEST})
        self.merge({"shop.py": SHOP.replace(">=", ">")})

        status, summary = self.run_job()

        self.assertEqual(status, "success")
        self.assertIn("## What this pull request changed", summary)
        self.assertIn("shop.fee(100)\n     before  0\n     after   5\n", summary)
        self.assertNotIn("could not compare", summary)

    def test_an_impossible_comparison_fails_and_says_why(self):
        self.commit({"shop.py": SHOP, "test_shop.py": "import missing_package\n"})
        self.merge({"shop.py": SHOP.replace(">=", ">")})

        status, summary = self.run_job()

        self.assertEqual(status, "failure")
        self.assertIn("Undertow could not compare this pull request", summary)
        self.assertIn("No test ran on both commits", summary)
        self.assertIn("test_shop.py  ModuleNotFoundError: No module named 'missing_package'", summary)
        self.assertNotIn("What this pull request changed", summary)

    def test_a_failed_installation_is_as_visible(self):
        self.commit({"shop.py": SHOP, "test_shop.py": TEST})
        self.merge({"shop.py": SHOP.replace(">=", ">")})

        status, summary = self.run_job(install="exit 1")

        self.assertEqual(status, "failure")
        self.assertIn("Undertow could not compare this pull request", summary)
        self.assertIn("The comparison did not start.", summary)

    def test_it_can_only_read_and_needs_no_trust(self):
        text = WORKFLOW.read_text()
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertNotIn("permissions", self.job)
        self.assertNotIn("secrets", text)
        self.assertNotIn("pull_request_target", text)
        # PyYAML reads the key "on" as true.
        self.assertEqual(self.workflow[True], "pull_request")
        checkout = self.job["steps"][0]
        self.assertRegex(checkout["uses"], r"^actions/checkout@[0-9a-f]{40}$")
        self.assertIs(checkout["with"]["persist-credentials"], False)
        self.assertEqual([step["uses"] for step in self.job["steps"] if "uses" in step], [checkout["uses"]])

    def test_it_installs_the_release_that_this_version_becomes(self):
        version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
        for path in (WORKFLOW, ROOT / "README.md", ROOT / "docs/installation.md"):
            self.assertIn(f"undertow@v{version}", path.read_text(), path)
