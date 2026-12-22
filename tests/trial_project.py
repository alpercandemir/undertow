"""Run installed commands inside a disposable project with its own Git history."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from fixtures import local_environment

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(sys.version_info < (3, 12), "undertow try observes calls with sys.monitoring")
class TrialProject(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.repo = self.work / "project"
        self.repo.mkdir()
        # The parser reads installed metadata, which a source checkout does not have.
        metadata = self.work / "metadata" / "undertow-0.dist-info"
        metadata.mkdir(parents=True)
        (metadata / "METADATA").write_text("Metadata-Version: 2.1\nName: undertow\nVersion: 0\n")
        self.env = dict(local_environment(), PYTHONPATH=os.pathsep.join((str(ROOT / "src"), str(metadata.parent))),
                        GIT_AUTHOR_NAME="Demo", GIT_AUTHOR_EMAIL="demo@example.invalid",
                        GIT_COMMITTER_NAME="Demo", GIT_COMMITTER_EMAIL="demo@example.invalid")
        self.git("init", "--quiet", "--template=", "--initial-branch=main")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args], env=self.env, text=True).strip()

    def write(self, files):
        for name, content in files.items():
            path = self.repo / name
            if content is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)

    def commit(self, files):
        self.write(files)
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "Change")
        return self.git("rev-parse", "HEAD")

    def undertow(self, *args, code=0, python=sys.executable, command="try"):
        run = subprocess.run([python, "-c", "from undertow.cli import main; raise SystemExit(main())",
                              command, *args], cwd=self.repo, env=self.env, text=True, capture_output=True, timeout=120)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def state(self):
        """Read every project and Git file. Only new objects may appear after a run."""
        return {path.relative_to(self.repo).as_posix(): path.read_bytes() for path in self.repo.rglob("*")
                if path.is_file() and not path.is_relative_to(self.repo / ".git" / "objects")
                and not path.is_relative_to(self.repo / ".undertow")}

    def report(self):
        path, = (self.repo / ".undertow").glob("try-*/report.json")
        return json.loads(path.read_text())
