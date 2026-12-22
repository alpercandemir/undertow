"""Build isolated, disposable Git histories."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


REPLAY = Path(__file__).resolve().parents[1] / "actions" / "behavior-replay"


def local_environment():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    return env


class GitReviewTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.worktree = self.directory / "worktree"
        self.bare = self.directory / "source.git"
        self.output = self.directory / "report"
        self.env = local_environment()
        self.env.update(
            GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
            GIT_AUTHOR_DATE="2000-01-01T00:00:00+00:00", GIT_COMMITTER_DATE="2000-01-01T00:00:00+00:00",
            GIT_ATTR_NOSYSTEM="1",
        )
        self.git("init", "--quiet", "--template=", "--initial-branch=main",
                 "--object-format=sha1", str(self.worktree), repo=self.directory)

    def git(self, *args, repo=None):
        return subprocess.check_output(
            ["git", "-C", str(repo or self.worktree), *args],
            env=self.env, text=True, timeout=20,
        ).strip()

    def commit(self, changes, message):
        for name, content in changes.items():
            path = self.worktree / name
            if content is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", message)
        return self.git("rev-parse", "HEAD")

    def comparison(self, before, after):
        self.base = self.commit(before, "Base")
        self.head = self.commit(after, "Head")
        self.git("clone", "--quiet", "--bare", "--template=", str(self.worktree), str(self.bare))

    def read_report(self):
        return json.loads((self.output / "report.json").read_text(encoding="utf-8"))
