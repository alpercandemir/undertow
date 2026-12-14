"""Run the live evaluators on a disposable corpus without editing frozen inputs."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from fixtures import GitReviewTest

ROOT = Path(__file__).resolve().parents[1]


class ReplaySourceTests(GitReviewTest):
    def test_live_evaluations_identify_the_checkout_worker_and_protocol(self):
        self.comparison({"click/__init__.py": "", "click/core.py": "n = 1", "click/testing.py": "",
                         "test_sample.py": "def test_sample(): pass"}, {"click/core.py": "n = 2"})
        repo = self.directory / "pallets/click.git"
        repo.parent.mkdir()
        self.bare.rename(repo)
        for name in ("actions", "src", "protocol"):
            (self.directory / name).symlink_to(ROOT / name, target_is_directory=True)
        evaluation = self.directory / "evaluation"
        evaluation.mkdir()
        for source in (ROOT / "evaluation").glob("*.py"):
            shutil.copy(source, evaluation)
        shutil.copytree(ROOT / "evaluation/probes", evaluation / "probes")
        (evaluation / "probes/click_options.py").write_text(
            "import click.core, click.testing\ndef probe(v: int): return click.core.n\n")
        case = {"id": "sample", "repository": "pallets/click", "base": self.base, "head": self.head,
                "classification": "unverified", "changes": []}
        for name in ("click-options-pilot", "historical", "click-stdin-regression"):
            (evaluation / f"{name}.json").write_text(json.dumps({"schema": 1, "kind": "synthetic", "cases": [case]}))
        for script, flag, path, field in (("click_options_pilot", "--repo", repo, "source_sha256"),
                                          ("product_value", "--repos", self.directory, "sources")):
            with self.subTest(script=script):
                output = self.directory / script
                result = subprocess.run([sys.executable, "-B", evaluation / f"{script}.py", flag, path,
                                         "--output", output], capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("observed_difference", result.stdout)
                sources = json.loads((output / "results.json").read_bytes())[field]
                for relative in ("actions/behavior-replay/discover.py", "src/undertow/coordinator.py",
                                 "src/undertow/python/worker.py", "src/undertow/python/runtime.py",
                                 "src/undertow/protocol.py", "protocol/v1.schema.json"):
                    self.assertEqual(sources.get(relative), hashlib.sha256((ROOT / relative).read_bytes()).hexdigest(),
                                     relative)
