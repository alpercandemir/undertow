"""Native adapter checks through v1 files and isolated checkout commands."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import test_adapter_contract
from fixtures import GitReviewTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.protocol import Adapter, ProtocolError

WORKER = [sys.executable, "-IB", ROOT / "src/undertow/python/worker.py"]
ACTIONS = ROOT / "actions/behavior-replay"


class PythonAdapterTests(GitReviewTest):
    def test_invalid_batch_cannot_import_the_target(self):
        marker = self.worktree / "imported"
        (self.worktree / "shop.py").write_text(
            "from pathlib import Path\nPath('imported').touch()\ndef echo(value): return value\n")
        scenario = {"id": "echo", "definition": {"path": "shop.py", "name": "echo", "type": "json"}}
        case = {"id": "sample", "input": 0}
        request = {"protocol_version": 1, "operation": "execute", "request_id": "test", "timeout_ms": 8000,
                   "params": {"revision": "a" * 40, "scenario": scenario, "cases": [case]}}
        source, target = self.directory / "request", self.directory / "response"
        valid = json.dumps(request)
        request["params"]["cases"].append(case)
        for frame in (json.dumps(request), valid.replace('"input": 0', '"input": 1e-500'), valid):
            source.write_text(frame)
            run = subprocess.run([*WORKER, source, target], cwd=self.worktree, capture_output=True, timeout=8)
            self.assertEqual(marker.exists(), frame == valid)
            self.assertEqual(run.returncode == 0, frame == valid)

    def test_discovered_probe_is_bound_to_reviewed_bytes_and_modules(self):
        probe = self.directory / "named.py"
        probe.write_text('from project import quote\nCASES = {"reserved": 2}\ndef probe(v): return quote(v)\n')
        adapter = Adapter([*WORKER, "--probe", probe, "--module", "project"])
        revision = self.commit({"src/project.py": "def quote(v): return False"}, "Base")
        plan, = adapter.call("discover", revision=revision, snapshot=self.worktree)["suggestions"]
        self.assertEqual(plan["cases"], [{"id": "reserved", "input": 2}])
        self.assertEqual(plan["scenario"]["definition"]["probe_sha256"],
                         hashlib.sha256(probe.read_bytes()).hexdigest())
        result = adapter.call("execute", revision=revision, snapshot=self.worktree, **plan)
        self.assertIs(result["cases"][0]["outcome"]["returned"], False)
        probe.write_text(probe.read_text().replace("quote(v)", "True"))
        with self.assertRaisesRegex(ProtocolError, "probe differs"):
            adapter.call("execute", revision=revision, snapshot=self.worktree, **plan)

    def test_checkout_entry_points_work_from_outside_the_repository(self):
        self.comparison({"src/shop.py": "def count(v: int): return 0"},
                        {"src/shop.py": "def count(v: int): return False"})
        probe = self.directory / "probe.py"
        probe.symlink_to(self.directory / "other.py")
        probe.write_text("from shop import count\ndef probe(n: int): return count(n)\n")
        source = ["--probe", probe, "--probe-module", "shop"]
        exact = ["--repo", self.worktree, "--base", self.base, "--head", self.head]

        def run(script, *args):
            subprocess.run([sys.executable, "-IB", ACTIONS / script, *args], cwd=self.directory,
                           env=self.env, check=True, capture_output=True, timeout=30)

        run("discover.py", *exact, "--output", "direct")
        direct = json.loads((self.directory / "direct/report.json").read_bytes())
        self.assertEqual(direct["findings"][0]["target"], "src/shop.py::count")
        run("discover.py", *exact, *source, "--output", "exact")
        report = json.loads((self.directory / "exact/report.json").read_bytes())
        self.assertEqual(report["findings"][0]["target"], "probe.py::probe")
        run("write_test.py", "--report", "exact/report.json", "--probe", probe,
            "--expect", "base", "--output", "draft.py")
        run("review.py", "--repo", self.worktree, "--against", "HEAD^", *source,
            "--expect", "base", "--output", self.output)
        self.assertEqual((self.directory / "exact/report.json").read_bytes(),
                         (self.output / "replay/report.json").read_bytes())
        self.assertEqual((self.directory / "draft.py").read_bytes(),
                         (self.output / "test_undertow_regression.py").read_bytes())

    def test_legacy_workers_still_read_their_original_arguments(self):
        (self.worktree / "shop.py").write_text("def count(v): return 0")
        snapshot = self.directory / "snapshot"
        snapshot.mkdir()
        request, result = self.directory / "request.json", self.directory / "result.json"
        request.write_text(json.dumps({"path": "shop.py", "name": "count", "inputs": ["2"], "type": "int"}))
        subprocess.run([sys.executable, "-IB", ACTIONS / "run_cases.py", request, result, self.worktree],
                       cwd=snapshot, check=True, timeout=10)
        self.assertEqual(json.loads(result.read_bytes()), [{"returned": 0}])
        test = self.directory / "test_export.py"
        test.write_text("from shop import count\ndef test_undertow_regression():\n"
                        "    observed = count(2)\n    assert observed is False\n")
        verify = [sys.executable, "-IB", ACTIONS / "verify_test.py", test, result,
                  json.dumps({"outcome": {"returned": 0}, "compares_exceptions": False})]
        subprocess.run([*verify, "shop"], cwd=snapshot, check=True, capture_output=True, timeout=10)
        self.assertEqual(json.loads(result.read_bytes()), "fail")
        missing = subprocess.run([*verify, "missing"], cwd=snapshot, capture_output=True, timeout=10)
        self.assertEqual(missing.returncode, 2)

    def test_probe_cannot_drop_a_declared_module_for_execution(self):
        probe = self.directory / "probe.py"
        probe.write_text("def probe(v: int): return v\n")
        revision = self.commit({"shop.py": "count = 2"}, "Base")
        adapter = Adapter([*WORKER, "--probe", probe, "--module", "shop"])
        plan, = adapter.call("discover", revision=revision)["suggestions"]
        plan["scenario"]["definition"]["modules"] = []
        with self.assertRaisesRegex(ProtocolError, "module"):
            adapter.call("execute", revision=revision, snapshot=self.worktree, **plan)

    def test_review_can_load_a_project_named_undertow_from_both_revisions(self):
        self.comparison({"src/undertow/__init__.py": "count = 0"},
                        {"src/undertow/__init__.py": "count = False"})
        probe = self.directory / "probe.py"
        probe.write_text("import undertow\ndef probe(v: int): return undertow.count\n")
        reviewed = subprocess.run([sys.executable, "-IB", ACTIONS / "review.py", "--repo", self.worktree,
                                   "--against", "HEAD^", "--probe", probe, "--probe-module", "undertow",
                                   "--expect", "head", "--output", self.output],
                                  capture_output=True, text=True, timeout=30)
        self.assertEqual(reviewed.returncode, 0, reviewed.stdout + reviewed.stderr)
        self.assertIn("pytest: base fail · head pass", reviewed.stdout)


class PythonContract(test_adapter_contract.AdapterContract):
    command = [sys.executable, "-IB", ROOT / "tests/python_contract.py"]

    def test_probe_supports_all_four_operations(self):
        self.assertEqual(self.adapter.operations, {"execute", "discover", "generate", "verify"})
