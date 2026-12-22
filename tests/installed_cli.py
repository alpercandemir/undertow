"""Run with a fresh interpreter containing the built wheel, outside the checkout."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(sys.executable).parent
CLI = BIN / "undertow"


class SourceDistribution(unittest.TestCase):
    def test_local_documentation_links_resolve_inside_the_archive(self):
        for name in ("README.md", "SECURITY.md", "docs/installation.md"):
            self.assertTrue((ROOT / name).is_file(), name)
        for document in ROOT.rglob("*.md"):
            text = document.read_text(encoding="utf-8")
            for link in re.findall(r'(?:\]\(|src="|href=")([^")]+)', text):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                with self.subTest(document=document.relative_to(ROOT), link=link):
                    target = (document.parent / url.path).resolve()
                    self.assertTrue(target.is_relative_to(ROOT) and target.exists(), url.path)


class Installed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.prefix == sys.base_prefix or not Path(sys.prefix).resolve().is_relative_to(Path.cwd()):
            raise RuntimeError("Use scripts/check-install.sh with a disposable environment.")

    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.repo = self.work / "project café"
        self.repo.mkdir()
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.work), "LC_ALL": "C.UTF-8",
                    "PYTHONSAFEPATH": "1", "PYTHONNOUSERSITE": "1", "GIT_CONFIG_NOSYSTEM": "1"}

    def cli(self, *args, code=0, cwd=None, answer=""):
        run = subprocess.run([CLI, *args], cwd=cwd or self.repo, env=self.env, input=answer,
                             text=True, capture_output=True, timeout=80)
        output = run.stdout + run.stderr
        self.assertNotIn("Traceback", output)
        self.assertEqual(run.returncode, code, output)
        return output

    def test_distribution(self):
        import undertow
        from importlib.metadata import files, version
        package = Path(undertow.__file__).parent
        self.assertTrue(package.resolve().is_relative_to(Path(sys.prefix).resolve()))
        self.assertIn(version("undertow"), self.cli("--version"))
        self.env["PATH"] = str(self.work)
        for name in ("try", "keep", "init", "doctor", "review", "export"):
            self.assertIn(name, self.cli("--help"))
            self.assertIn(name, self.cli(name, "--help"))
        self.cli("discover", code=2)
        self.cli("review", "--head", "a", "--head", "b", code=2)
        for resource in ("protocol/v1.schema.json", "schema/undertow-v1.schema.json"):
            self.assertEqual((package / resource).read_bytes(), (ROOT / resource).read_bytes())
        for path in (ROOT / "src/undertow").glob("*/*"):
            if path.name == "worker.py" or path.suffix in (".mjs", ".json"):
                self.assertEqual((package / path.parent.name / path.name).read_bytes(), path.read_bytes())
        self.assertFalse(any("node_modules" in item.parts for item in files("undertow")))

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True).strip()

    def history(self, name="stock.py", before="def stock(n: int): return n\n", after=None):
        self.git("init", "-q", "--template=")
        self.git("config", "user.name", "Demo")
        self.git("config", "user.email", "demo@example.invalid")
        for label, content in (("base", before), ("head", after or "def stock(n: int): return n or False\n")):
            (self.repo / name).write_text(content)
            self.git("add", ".")
            self.git("commit", "-qm", label)
        self.base, self.head = self.git("rev-parse", "HEAD^"), self.git("rev-parse", "HEAD")

    @unittest.skipIf(sys.version_info < (3, 12), "undertow try observes calls with sys.monitoring")
    def test_try_needs_no_setup(self):
        self.history()
        self.git("reset", "-q", "--soft", self.base)
        (self.repo / "stock.py").write_text("def stock(n): return n\n")
        (self.repo / "test_stock.py").write_text("from stock import stock\n\ndef test_empty():\n    assert stock(0) == 0\n")
        self.git("add", ".")
        self.git("commit", "-qm", "tested")
        (self.repo / "stock.py").write_text("def stock(n): return n or False\n")
        self.git("commit", "-qam", "boolean", "--quiet")
        output = self.cli("try", "--against", "HEAD^")
        self.assertIn("your tests still pass", output)
        self.assertIn("stock.stock(0)\n     before  0\n     after   False\n", output)
        self.assertIn("Saved test_stock_kept.py", self.cli("keep", "old"))
        self.assertIn("assert type(result) is int\n", (self.repo / "test_stock_kept.py").read_text())

    def test_init(self):
        from jsonschema import validate
        import yaml
        sentinel = self.work / "executed"
        prefix = f"open({str(sentinel)!r}, 'a').close()\n"
        self.history(before=prefix + "def stock(n: int): return n", after=prefix + "def stock(n: int): return n+1")
        self.assertIn("stock.py::stock", self.cli("init"))
        config = self.repo / "undertow.yml"
        doc = yaml.safe_load(config.read_text())
        validate(doc, json.loads((ROOT / "schema/undertow-v1.schema.json").read_bytes()))
        probe = self.repo / doc["python"]["probe"]
        self.assertIn("stock", probe.read_text())
        original = (config.read_bytes(), probe.read_bytes())
        config.unlink()
        probe.unlink()
        self.cli("init")
        self.assertEqual(original, (config.read_bytes(), probe.read_bytes()))
        config.write_text("# my changes")
        probe.write_text("# custom")
        self.assertIn("preserved", self.cli("init"))
        self.assertEqual(config.read_text(), "# my changes")
        config.unlink()
        self.cli("init", code=2)
        self.assertEqual(probe.read_text(), "# custom")
        self.assertFalse(config.exists() or sentinel.exists())


    def test_ambiguous_or_unsupported(self):
        before = "def a(x: int): return 1\ndef b(x: int): return 1"
        self.history(before=before, after=before.replace("return 1", "return 2"))
        self.assertIn("--target", self.cli("init", code=1))
        self.assertFalse((self.repo / "undertow.yml").exists())
        self.assertIn("stock.py::b", self.cli("init", "--target", "stock.py::b"))
        (self.repo / "undertow.yml").unlink()
        self.assertIn("command", self.cli("init", "--against", "HEAD", code=1))
        self.assertFalse((self.repo / "undertow.yml").exists())

    def test_native_discovery(self):
        import yaml
        self.history("price.ts", "export function price() { return 1 }", "export function price() { return 2 }")
        output = self.cli("init")
        self.assertIn("price.ts::price", output)
        config = yaml.safe_load((self.repo / "undertow.yml").read_text())
        self.assertEqual(config["javascript"], {"module": "./price.ts", "export": "price"})
        self.assertEqual(config["cases"], {"omitted": []})

    def test_doctor(self):
        self.history()
        self.cli("init")
        output = self.cli("doctor")
        for detail in ("merge base", self.base, self.head, "uncommitted", "pytest", "python"):
            self.assertIn(detail, output)
        self.assertIn("fetch", self.cli("doctor", "--against", "absent", code=1))
        self.assertIn("Git", self.cli("doctor", "--repo", self.work, code=1))
        self.env["PATH"] = str(self.work)
        self.assertIn("Git", self.cli("doctor", code=1))
        config = self.repo / "undertow.yml"
        for body in ("version: 2", "env: [private-value]", "version: 1\nversion: 1", "invalid: ["):
            config.write_text(body)
            result = self.cli("doctor", code=2)
            self.assertIn("configuration", result)
            self.assertNotIn("private-value", result)

    def test_missing_tools(self):
        self.history()
        config = self.repo / "undertow.yml"
        config.write_text('version: 1\nname: ship\ncommand: [missingtool, ./stock.py, private]\ncases: {one: 1}')
        message = self.cli("doctor", code=1)
        self.assertIn("PATH", message)
        self.assertNotIn("private", message)
        shutil.copy(ROOT / "examples/javascript-replay/javascript/undertow.yml", config)
        for tool in ("git", "cp"):
            (self.work / tool).symlink_to(shutil.which(tool))
        self.env["PATH"] = str(self.work)
        self.assertIn("Node.js 24 or 26", self.cli("doctor", code=1))
        node = self.work / "node"
        node.write_text("#!/bin/sh\necho v22.0.0\n")
        node.chmod(0o755)
        self.assertIn("Node.js 24 or 26", self.cli("doctor", code=1))

    def test_missing_assets(self):
        import undertow
        package = Path(undertow.__file__).parent
        self.history()
        self.cli("init")
        for relative in ("protocol/v1.schema.json", "schema/undertow-v1.schema.json", "python/worker.py",
                         "javascript/invoke.mjs", "javascript/reporter.mjs", "javascript/package-lock.json"):
            if relative.startswith("javascript/"):
                shutil.copy(ROOT / "examples/javascript-replay/javascript/undertow.yml", self.repo)
            path = package / relative
            backup = self.work / "removed"
            path.rename(backup)
            try:
                self.assertIn("reinstall", self.cli("doctor", code=1).lower())
            finally:
                backup.rename(path)

    def test_python_review(self):
        self.history()
        for tool in ("git", "cp"):
            (self.work / tool).symlink_to(shutil.which(tool))
        self.env["PATH"] = str(self.work)
        self.cli("init")
        (self.repo / "stock.py").write_text("raise SystemExit")
        (self.repo / "undertow.py").write_text("raise SystemExit")
        config = self.repo / "undertow.yml"
        with config.open("a") as stream:
            stream.write("max_findings: 2\nrepeats: 2\n")
        run = self.work / "résultats here"
        output = self.cli("review", "--repo", self.repo, "--output", run, "--max-findings", "1",
                          "--repeats", "3", cwd=self.work)
        report = json.loads((run / "report.json").read_bytes())
        self.assertEqual((report["base"]["sha"], report["head"]["sha"]), (self.base, self.head))
        self.assertEqual(report["max_findings"], 1)
        self.assertEqual(report["coverage"]["counts"], {"confirmed_difference": 1, "not_evaluated": 5})
        finding, = report["findings"]
        self.assertIs(finding["head"]["returned"], False)
        for detail in ("Partial coverage", finding["evidence_id"], '{"returned": 0}', '{"returned": false}',
                       "undertow export", str(run)):
            self.assertIn(detail, output)
        self.assertTrue((run / "summary.md").is_file())
        self.cli("review", "--output", run, code=2)
        self.assertEqual((self.repo / "stock.py").read_text(), "raise SystemExit")
        self.cli("review", "--timeout-ms", "20", code=2)

    def test_export_python(self):
        self.history()
        self.cli("init")
        self.cli("review", "--output", "review", "--repeats", "3")
        args = ("export", "--evidence", "review", "--expect", "base")
        self.cli(*args, "--output", "draft", "--draft-only")
        self.assertFalse((self.repo / "draft/verification.json").exists())
        self.assertIn("base pass", self.cli(*args, "--output", "proof"))
        test = self.repo / "proof/test_undertow_regression.py"
        self.assertEqual((self.repo / "draft/draft.py").read_bytes(), test.read_bytes())
        record = json.loads((test.parent / "verification.json").read_bytes())
        self.assertTrue(record["verified"])
        self.assertEqual((record["base"], record["head"]), ("pass", "fail"))
        self.assertEqual(record["proofs"]["head"]["actual"], {"returned": False})
        test.write_text("my edits")
        self.cli(*args, "--output", "proof", code=2)
        self.assertEqual(test.read_text(), "my edits")
        self.cli("export", "--evidence", "review", code=2)

    def test_stale_evidence(self):
        self.history()
        self.cli("init")
        self.cli("review", "--output", "saved")
        args = ("export", "--evidence", "saved", "--expect", "head", "--output", "no", "--draft-only")
        config = self.repo / "undertow.yml"
        probe = self.repo / "undertow_probe.py"
        report = self.repo / "saved/report.json"
        receipt = self.repo / "saved/review.json"
        doc = json.loads(report.read_bytes())
        finding, = doc["findings"]
        for file, edits in (
            (receipt, [json.dumps(json.loads(receipt.read_bytes()) | {"version": True})]),
            (config, [config.read_text().replace("name: stock", "name: other")]),
            (probe, [probe.read_text().replace("sample_1", "changed")]),
            (report, ["null", "{", "{}", json.dumps(doc | {"findings": [finding, finding]}),
                      json.dumps(doc | {"head": {"sha": self.base}}),
                      json.dumps(doc | {"findings": [finding | {"input": "2"}]})]),
        ):
            original = file.read_bytes()
            for edit in edits:
                file.write_text(edit)
                self.cli(*args, code=1)
                self.assertFalse((self.repo / "no").exists())
            file.write_bytes(original)
        self.git("commit", "--allow-empty", "-qm", "move")
        self.cli(*args, code=1)
        report.unlink()
        self.cli(*args, code=1)

    def test_selection(self):
        self.history(after="def stock(n: int): return 100")
        self.cli("init")
        self.cli("review", "--max-findings", "2", "--output", "run")
        first, second = json.loads((self.repo / "run/report.json").read_bytes())["findings"]
        args = ("export", "--evidence", "run", "--output", "test")
        self.assertIn("--finding", self.cli(*args, "--expect", "base", code=1))
        self.assertIn("Unknown", self.cli(*args, "--expect", "head", "--finding", "bad", code=1))
        self.cli(*args, "--expect", "ask", answer="skip\n")
        self.assertFalse((self.repo / "test").exists())
        self.assertIn("head pass", self.cli(*args, "--expect", "ask", answer="2\nhead\n"))
        record = json.loads((self.repo / "test/verification.json").read_bytes())
        self.assertEqual(record["evidence_id"], second["evidence_id"])
        self.assertEqual((record["base"], record["head"]), ("fail", "pass"))
        self.assertEqual(record["proofs"]["base"]["actual"], {"returned": 1})

    def test_native_export_requires_the_reviewed_nested_argument_order(self):
        import hashlib

        self.history("api.mjs", "export function first(x) { return Object.keys(x.items[0])[0] }",
                     'export function first(x) { return "b" }')
        config = self.repo / "undertow.yml"
        original = """version: 1
name: first
javascript: {module: ./api.mjs, export: first}
cases: {ordered: [{items: [{a: 0, b: 1}]}]}
"""
        config.write_text(original)
        self.cli("review", "--output", "run")
        args = ("export", "--evidence", "run", "--expect", "base")
        config.write_text(original.replace("a: 0, b: 1", "b: 1, a: 0"))
        for output, flags in (("draft", ["--draft-only"]), ("verified", [])):
            with self.subTest(output=output):
                self.cli(*args, *flags, "--output", output, code=1)
                self.assertFalse((self.repo / output).exists())
        self.cli("review", "--output", "edited")
        report = json.loads((self.repo / "edited/report.json").read_bytes())
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 1})
        config.write_text(original)
        self.assertIn("base pass", self.cli(*args, "--output", "restored"))

        # The reviewed case record must agree even with a refreshed file checksum.
        path = self.repo / "run/report.json"
        doc = json.loads(path.read_bytes())
        doc["cases"][0]["case"]["input"][0]["items"][0] = {"b": 1, "a": 0}
        path.write_text(json.dumps(doc))
        receipt = self.repo / "run/review.json"
        record = json.loads(receipt.read_bytes())
        record["report_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        receipt.write_text(json.dumps(record))
        self.cli(*args, "--output", "mismatch", "--draft-only", code=1)
        self.assertFalse((self.repo / "mismatch").exists())

    def test_native_export_checks_report_version_and_case_types(self):
        import hashlib
        self.history("api.mjs", "export function price(x) { return x }", "export function price(x) { return null }")
        self.cli("init")
        self.cli("review", "--output", "run")
        report = self.repo / "run/report.json"
        receipt = self.repo / "run/review.json"
        original = report.read_bytes()
        selected = json.loads(original)["findings"][1]["evidence_id"]
        for change in ("version", "input"):
            with self.subTest(change=change):
                doc = json.loads(original)
                if change == "version":
                    doc["schema_version"] = True
                else:
                    doc["cases"][1]["case"]["input"] = [0]
                report.write_text(json.dumps(doc))
                # Exercise semantic validation even for a matching byte checksum.
                record = json.loads(receipt.read_bytes())
                record["report_sha256"] = hashlib.sha256(report.read_bytes()).hexdigest()
                receipt.write_text(json.dumps(record))
                self.cli("export", "--evidence", "run", "--expect", "head", "--finding", selected,
                         "--draft-only", "--output", change, code=1)
                self.assertFalse((self.repo / change).exists())

    def test_native_export(self):
        self.history("api.mjs", "export function price(x) { return x }", "export function price(x) { return null }")
        self.cli("init")
        self.cli("doctor")
        self.assertIn("Finding 2", self.cli("review", "--output", "run"))
        first, second = json.loads((self.repo / "run/report.json").read_bytes())["findings"]
        args = ("export", "--evidence", "run", "--expect", "base", "--finding", second["evidence_id"])
        self.cli(*args, "--output", "proof")
        proof = self.repo / "proof"
        self.assertTrue((proof / "regression.test.mjs").is_file())
        record = json.loads((proof / "verification.json").read_bytes())
        self.assertTrue(record["verified"])
        self.assertEqual((record["base"], record["head"]), ("pass", "fail"))
        self.assertEqual(record["proofs"]["head"]["actual"], {"returned": None})
        self.assertEqual(record["evidence_id"], second["evidence_id"])
        config = self.repo / "undertow.yml"
        config.write_text(config.read_text().replace("false", "0"))
        self.cli(*args, "--draft-only", code=1)

    def test_typescript_export(self):
        self.history("stock.ts", "export function stock() { return 0 }", "export function stock() { return false }")
        (self.repo / "stock.js").write_text("throw Error('stale')")
        self.cli("init")
        self.cli("review", "--output", "run")
        self.cli("export", "--evidence", "run", "--expect", "head", "--output", "test")
        record = json.loads((self.repo / "test/verification.json").read_bytes())
        self.assertEqual((record["base"], record["head"]), ("fail", "pass"))
        self.assertEqual(record["proofs"]["base"]["actual"], {"returned": 0})
        self.assertTrue((self.repo / "test/regression.test.mjs").is_file())

    def execution_only(self, example, name, old, new, kind):
        project = ROOT / "examples" / example
        source = (project / name).read_text()
        self.history(name, source, source.replace(old, new))
        config = self.repo / "custom.yml"
        config.write_bytes((project / "undertow.yml").read_bytes())
        if kind == "command":
            with config.open("a") as stream:
                stream.write("env: {DEMO: private-value}\n")
        self.cli("doctor", "--config", config)
        output = self.cli("review", "--config", config, "--output", "run")
        self.assertIn("unsupported", output)
        self.assertNotIn("undertow export", output)
        folder = self.repo / "run"
        report = json.loads((folder / "report.json").read_bytes())
        self.assertEqual((report["kind"], report["status"]), (kind, "observed_difference"))
        finding, = report["findings"]
        self.assertIn(finding["evidence_id"], output)
        data = output + "".join(path.read_text() for path in folder.iterdir())
        for private in ("private-value", "tea", "./orders.py"):
            self.assertNotIn(private, data)
        result = self.cli("export", "--evidence", folder, "--expect", "base", "--config", config,
                          "--output", "no", code=1)
        self.assertIn("unsupported", result)
        self.assertFalse((self.repo / "no").exists())

    def test_command(self):
        self.execution_only("command-replay/python", "shipping.py", ">= 50", "> 50", "command")

    def test_http(self):
        self.execution_only("http-replay", "orders.py", '"discount": 0', '"discount": None', "http")

    def test_http_receipt_binds_payload_order(self):
        project = ROOT / "examples/http-replay"
        source = (project / "orders.py").read_text().replace('{"sku": "tea"}', '{"sku": "tea", "qty": 1}')
        self.history("orders.py", source, source.replace('"discount": 0', '"discount": None'))
        config = (project / "undertow.yml").read_text().replace("{sku: tea}", "{sku: tea, qty: 1}")
        hashes = []
        for name, text in (("first", config), ("second", config.replace("sku: tea, qty: 1", "qty: 1, sku: tea"))):
            (self.repo / "undertow.yml").write_text(text)
            self.cli("review", "--output", name)
            receipt = json.loads((self.repo / name / "review.json").read_bytes())
            hashes.append(receipt["configuration_sha256"])
        self.assertNotEqual(*hashes)

    def test_installed_project_dependency(self):
        self.history(before="import yaml\ndef stock(n: int): return n",
                     after="import yaml\ndef stock(n: int): return n or False")
        self.cli("init")
        self.cli("review", "--output", "run")
        self.cli("export", "--evidence", "run", "--expect", "head")

    def test_interrupt_and_timeout(self):
        import time
        marker = self.work / "running"
        source = f"import time, os\nopen({str(marker)!r},'w').write(str(os.getpid()))\ntime.sleep(20)\n"
        self.history("wait.py", source, source + "# changed")
        config = self.repo / "undertow.yml"
        config.write_text("version: 1\nname: slow\ncommand: [python3, ./wait.py]\ncases: {wait: null}\n")
        scratch = self.work / "temp"
        scratch.mkdir()
        self.env["TMPDIR"] = str(scratch)
        output = self.cli("review", "--timeout-ms", "100", "--output", "slow", code=1)
        self.assertIn("Coverage unavailable", output)
        self.assertIn("timeout", output)
        marker.unlink(missing_ok=True)
        with subprocess.Popen([CLI, "review", "--output", "stop"], env=self.env, cwd=self.repo,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as job:
            for _ in range(200):
                if marker.exists() and marker.stat().st_size:
                    break
                time.sleep(0.03)
            job.terminate()
            job.communicate(timeout=5)
            self.assertEqual(job.returncode, 130)
        pid = int(marker.read_text())
        try:
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
        finally:
            try:
                os.kill(pid, 9)
            except ProcessLookupError:
                pass
        self.assertEqual(list(scratch.iterdir()), [])
        self.assertFalse((self.repo / "stop/review.json").exists())

    def test_git_history(self):
        self.history()
        self.cli("init")
        tree = self.git("rev-parse", "HEAD^{tree}")
        other = self.git("commit-tree", tree, "-m", "unrelated")
        self.assertIn("one merge base", self.cli("doctor", "--against", other, code=1))
        left = self.git("commit-tree", tree, "-p", other, "-p", self.head, "-m", "left")
        right = self.git("commit-tree", tree, "-p", self.head, "-p", other, "-m", "right")
        self.assertIn("one merge base", self.cli("review", "--against", left, "--head", right, code=1))
        self.env["GIT_DIR"] = str(self.work / "wrong")
        self.assertIn(self.base, self.cli("doctor"))

    def test_unrelated_failure(self):
        self.history()
        self.cli("init")
        with (self.repo / "undertow_probe.py").open("a") as probe:
            probe.write("\ndef setup_function(): raise AssertionError('private failure')\n")
        self.cli("review", "--output", "saved")
        output = self.cli("export", "--expect", "head", "--output", "proof", "--evidence", "saved", code=1)
        self.assertNotIn("private failure", output)
        proof = self.repo / "proof"
        record = json.loads((proof / "verification.json").read_bytes())
        self.assertNotIn("private failure", str(record))
        self.assertFalse(record["verified"])
        self.assertEqual(record["head"], "unavailable")
        self.assertFalse((proof / "test_undertow_regression.py").exists())

    def run_pr_example(self, setup_failure=False, requirements=""):
        import yaml
        workflow = yaml.load((ROOT / "docs/examples/undertow-pr.yml").read_text(), Loader=yaml.BaseLoader)
        caller = workflow["jobs"]["review"]
        self.assertEqual(caller["permissions"], {"contents": "read", "actions": "read", "pull-requests": "write"})
        path, revision = caller["uses"].split("@")
        self.assertRegex(revision, "^[a-f0-9]{40}$")
        self.assertEqual(path, "alpercandemir/undertow/.github/workflows/review.yml")
        callee = ROOT / path.removeprefix("alpercandemir/undertow/")
        workflow = yaml.load(callee.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow["on"]), {"workflow_call"})
        job = workflow["jobs"]["review"]
        self.assertEqual(job["permissions"], {"contents": "read"})
        self.assertIn("github.event_name == 'pull_request'", job["if"])
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", job["if"])
        checkout = job["steps"][1]["with"]
        self.assertEqual(checkout["ref"], "${{ github.event.pull_request.base.sha }}")
        self.assertEqual(checkout["fetch-depth"], "0")
        self.assertEqual(checkout["persist-credentials"], "false")
        step = next(s for s in job["steps"] if s.get("id") == "review")
        self.assertEqual(step["env"]["HEAD_SHA"], "${{ github.event.pull_request.head.sha }}")
        upload = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact@"))
        self.assertIn("!cancelled() && steps.review.outputs.complete == 'true'", upload["if"])

        self.git("switch", "-q", "--detach", self.base)
        self.git("add", ".")
        self.git("commit", "--allow-empty", "-qm", "Advance target branch")
        summary = self.work / "summary"
        outputs = self.work / "outputs"
        outputs.touch()
        env = dict(self.env, PATH=str(BIN) + os.pathsep + self.env["PATH"],
                   RUNNER_TEMP=str(self.work), GITHUB_STEP_SUMMARY=str(summary),
                   GITHUB_OUTPUT=str(outputs), HEAD_SHA=self.head, REQUIREMENTS=requirements)
        run = subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], cwd=self.repo,
                             env=env, capture_output=True, text=True, timeout=60)
        evidence = self.work / "undertow-review"
        if setup_failure:
            self.assertEqual(run.returncode, 1)
            self.assertIn("Installation failed", summary.read_text())
            self.assertNotIn("six", run.stdout + run.stderr + summary.read_text())
            self.assertFalse(evidence.exists())
            self.assertEqual(outputs.read_text(), "setup_failed=true\n")
            return
        self.assertIn("complete=true", outputs.read_text(), run.stderr + summary.read_text())
        self.assertEqual(set(upload["with"]["path"].splitlines()),
                         {"${{ runner.temp }}/undertow-review/" + name
                          for name in ("summary.md", "report.json", "review.json", "environment.json", "plan.json",
                                       "additional/*/report.json", "additional/*/review.json",
                                       "additional/*/environment.json")})
        self.assertEqual(summary.read_bytes(), (evidence / "summary.md").read_bytes())
        report = json.loads((evidence / "report.json").read_bytes())
        receipt = json.loads((evidence / "review.json").read_bytes())
        self.assertEqual((receipt["base"], receipt["head"]), (self.base, self.head))
        import hashlib
        environment = (evidence / "environment.json").read_bytes()
        self.assertEqual(receipt["environment_sha256"], hashlib.sha256(environment).hexdigest())
        self.env["UNDERTOW_SETUP"] = str(self.work / "undertow-setup")
        self.assertFalse({"verify", "tests"} & {s.get("id") for s in job["steps"]})
        self.assertFalse(list(self.work.rglob("verification.json")))
        self.assertFalse((self.work / "undertow-tests").exists())
        self.assertFalse((self.work / "undertow-exports").exists())
        return run, evidence, report

    def verify_pr_choice(self, evidence, finding, choice):
        import hashlib
        import zipfile
        root = self.work / "fresh"
        root.mkdir()
        archive = root / "review.zip"
        with zipfile.ZipFile(archive, "w") as output:
            for path in evidence.rglob("*"):
                if path.is_file() and (path.name != "summary.md" or path.parent == evidence):
                    output.write(path, path.relative_to(evidence))
        index = json.loads((evidence / "plan.json").read_bytes())
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        binding = dict(reference=f"ut1.3.101.1.51.{checksum}.{finding['evidence_id']}",
                       target=self.git("rev-parse", "HEAD"), base=self.base, head=self.head, engine="local",
                       choice=choice, requirements="", plan=index["plan_sha256"], receipt=index["receipt_sha256"][0])
        (root / "request.json").write_text(json.dumps(binding))
        env = dict(self.env, RUNNER_TEMP=str(root), GITHUB_STEP_SUMMARY=str(root / "summary"),
                   GITHUB_OUTPUT=str(root / "outputs"))
        env.pop("UNDERTOW_SETUP")
        run = subprocess.run([sys.executable, "-IBm", "undertow.adoption"], cwd=self.repo,
                             env=env, capture_output=True, text=True, timeout=90)
        self.assertEqual(run.returncode, 0, run.stderr + (root / "summary").read_text())
        proof = json.loads((root / "proposal/proof.json").read_bytes())
        self.assertEqual(proof["placement"][choice]["status"], "pass")
        self.assertEqual(proof["sha256"], hashlib.sha256((root / "proposal/test.txt").read_bytes()).hexdigest())

    def test_pr_example_failed_install_cannot_be_a_finding(self):
        (self.repo / "requirements.txt").write_text("six==0.0.0")
        self.history()
        self.cli("init")
        self.run_pr_example(setup_failure=True)

    def test_pr_example_dependency_conflict_blocks_review(self):
        (self.repo / "requirements.txt").write_text("requests==2.32.5\nidna==2.4\n")
        self.history()
        self.cli("init")
        self.run_pr_example(setup_failure=True)

    def test_pr_example_installs_pinned_fee_dependency_without_input(self):
        (self.repo / "requirements.txt").write_text("six==1.17.0\n")
        (self.repo / "tests").mkdir()
        (self.repo / "tests/test_existing.py").write_text("def test_existing(): assert True")
        fee = "import six\ndef calculate_fee(amount: int) -> int: return int(six.PY3) * "
        self.history("payment.py", fee + "(0 if amount >= 100 else 5)",
                     fee + "(0 if amount > 100 else 5)")
        for name in ("undertow.yml", "undertow_probe.py"):
            shutil.copyfile(ROOT / "tests/data/payment" / name, self.repo / name)
        run, evidence, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0, (run.stdout, report.get("notes")))
        self.assertEqual(report["coverage"]["comparable"], 6)
        self.verify_pr_choice(evidence, report["findings"][0], "base")

        (self.work / "undertow-setup" / self.head / "packages/six.py").write_text("PY3 = True")
        self.assertIn("environment", self.cli("export", "--against", self.base, "--head", self.head,
                                              "--evidence", evidence, "--expect", "base", code=1))

    def test_pr_example_legacy_target_pins_resolve_public_transitive_wheels(self):
        self.history(before="import dateutil, six\ndef stock(n: int): return n",
                     after="import dateutil, six\ndef stock(n: int): return n or False")
        self.cli("init")
        workflow = self.repo / ".github/workflows/undertow.yml"
        workflow.parent.mkdir(parents=True)
        caller = (ROOT / "docs/examples/undertow-pr.yml").read_text()
        workflow.write_text(caller.replace("  review:\n", "  review:\n    with: {requirements: pins.txt}\n"))
        (self.repo / "pins.txt").write_text("python-dateutil==2.9.0.post0")
        run, evidence, report = self.run_pr_example(requirements="pins.txt")
        self.assertEqual(run.returncode, 0, run.stdout)
        environment = json.loads((evidence / "environment.json").read_bytes())
        for side in ("base", "head"):
            self.assertEqual({item["name"] for item in environment[side]["packages"]},
                             {"python-dateutil", "six"})

    def test_pr_example_uses_each_projects_version_without_engine_imports(self):
        api = self.repo / "api"
        api.mkdir()
        (self.repo / "undertow-setup.toml").write_text('root="api"')
        (api / "payment.py").write_text("""import importlib.util
import six
def calculate_fee(amount: int):
    if importlib.util.find_spec("jsonschema") or importlib.util.find_spec("undertow"):
        raise ImportError
    return six.__version__
""")
        (self.repo / "payment.py").write_text("raise RuntimeError('wrong root')")
        doc = '[project]\ndependencies = ["six=={}"]'
        self.history("api/pyproject.toml", doc.format("1.16.0"), doc.format("1.17.0"))
        (self.repo / "undertow.yml").write_text(
            "version: 1\nname: fee\npython: {probe: ./probe.py, modules: [payment]}")
        (self.repo / "probe.py").write_text(
            'from payment import calculate_fee\nCASES={"fee":100}\ndef probe(x): return calculate_fee(x)')
        run, _, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0, run.stdout)
        finding, = report["findings"]
        self.assertEqual(finding["base"], {"returned": "1.16.0"})
        self.assertEqual(finding["head"], {"returned": "1.17.0"})

    def test_pr_example_reproduces_hosted_payment_review(self):
        fixture = ROOT / "tests/data/payment"
        expected = json.loads((fixture / "session14.json").read_bytes())
        self.history("payment.py", "def calculate_fee(amount): return 0 if amount >= 100 else 5",
                     "def calculate_fee(amount): return 5 if amount <= 100 else 0")
        for name in ("undertow.yml", "undertow_probe.py"):
            shutil.copyfile(fixture / name, self.repo / name)
        run, _, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for key in ("coverage", "cases", "findings"):
            self.assertEqual(json.dumps(report[key], sort_keys=True),
                             json.dumps(expected[key], sort_keys=True))
        self.assertEqual(len(list(self.work.rglob("verification.json"))), 0)

    def test_pr_example_unrelated_failure_offers_no_tests(self):
        # Keep this a configured-only proof. A separate automatic probe would
        # intentionally have no setup_function and could verify independently.
        self.history(before="def stock(n): return n", after="def stock(n): return n or False")
        (self.repo / "undertow.yml").write_text(
            "version: 1\nname: stock\npython: {probe: ./undertow_probe.py, modules: [stock]}")
        (self.repo / "undertow_probe.py").write_text(
            "from stock import stock\nCASES={'zero': 0}\ndef probe(n): return stock(n)\n")
        with (self.repo / "undertow_probe.py").open("a") as probe:
            probe.write("\ndef setup_function(): raise AssertionError('unrelated')\n")
        run, _, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0)
        self.assertEqual(report["status"], "observed_difference")
        self.assertNotIn("tests=true", (self.work / "outputs").read_text())
        self.assertFalse(list(self.work.rglob("test_undertow_regression.py")))

    def test_pr_example_command_difference_only_uploads_evidence(self):
        self.history("command.py", "print(1)", "print(2)")
        (self.repo / "undertow.yml").write_text("""version: 1
name: value
command: [python3, ./command.py]
cases: {example: null}
""")
        run, _, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0)
        self.assertEqual(report["status"], "observed_difference")
        self.assertNotIn("tests=true", (self.work / "outputs").read_text())
        self.assertFalse((self.work / "undertow-tests").exists())

    def test_pr_example_builds_typescript_with_locked_project_dependencies(self):
        for path in (ROOT / "tests/data/locked").glob("*.json"):
            shutil.copyfile(path, self.repo / path.name)
        (self.repo / "api.js").write_text("throw Error('stale build')")
        source = 'import number from "is-number"; export function fee(x: number) { return number(x) ? 5 : 0 }'
        self.history("api.ts", source, source.replace("? 5", "? 10"))
        (self.repo / "undertow.yml").write_text("""version: 1
name: price
javascript: {module: ./api.ts, export: fee}
cases: {price: [100]}
""")
        run, _, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0, run.stdout)
        finding, = report["findings"]
        self.assertEqual(finding["base"]["observation"], {"returned": 5})
        self.assertEqual(finding["head"]["observation"], {"returned": 10})

    def test_pr_example_keeps_native_findings_separate(self):
        self.history("api.mjs", "export function price(x) { return x }", "export function price(x) { return null }")
        (self.repo / "undertow.yml").write_text("""version: 1
name: price
javascript: {module: ./api.mjs, export: price}
cases: {zero: [0], boolean: [false]}
""")
        run, _, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0)
        self.assertEqual(len(report["findings"]), 2)

    def test_pr_example_compares_the_branch_and_keeps_exportable_evidence(self):
        self.history()
        self.cli("init")
        run, evidence, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual((report["base"]["sha"], report["head"]["sha"]), (self.base, self.head))
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["status"], "observed_difference")
        self.assertIn("base pass · head fail", self.cli(
            "export", "--against", self.base, "--head", self.head,
            "--evidence", evidence, "--expect", "base"))

    def test_pr_example_retains_unavailable_comparison_with_diagnostics(self):
        self.history(after="def stock(n: int): return object()\n")
        self.cli("init")
        run, evidence, report = self.run_pr_example()
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertEqual(report["status"], "unavailable")
        self.assertIn("Comparison unavailable", (evidence / "summary.md").read_text())

    def test_pr_example_threshold_with_only_the_caller(self):
        caller = self.repo / ".github/workflows/undertow.yml"
        caller.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "docs/examples/undertow-pr.yml", caller)
        fee = "def fee(amount: int) -> int: return 0 if amount >= 100 else 5"
        self.history("payment.py", fee, fee.replace(">=", ">"))
        run, evidence, report = self.run_pr_example()
        self.assertEqual(run.returncode, 0)
        self.assertFalse((self.repo / "undertow.yml").exists())
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 2, "confirmed_difference": 1})
        finding, = report["findings"]
        self.assertEqual((finding["input"], finding["base"], finding["head"]),
                         (100, {"returned": 0}, {"returned": 5}))
        plan = json.loads((evidence / "plan.json").read_bytes())
        group, = plan["plan"]["groups"]
        self.assertEqual(group["target"], "payment.py::fee")
        self.assertEqual([case["input"] for case in group["cases"]], [99, 100, 101])
        self.assertEqual(group["repeats"], 2)

    def test_threshold(self):
        self.history(before="def ships(n: int): return n >= 50", after="def ships(n: int): return n > 50")
        self.cli("init")
        result = self.cli("review", "--output", "run")
        self.assertIn("probe(50)", result)
        self.cli("export", "--expect", "head", "--evidence", "run")

    def test_config_diagnostics(self):
        self.history()
        config = self.repo / "undertow.yml"
        config.write_text("version: 1\nname: a\ncommand: [./app]\ncases: {a: true}\nrepeats: private-value")
        result = self.cli("doctor", code=2)
        self.assertNotIn("private-value", result)
        self.assertIn("repeats", result)
        self.cli("review", "--repeats", "3", code=2)
        config.write_text("version: 1\nname: a\npython: {probe: ./missing.py, modules: [api]}")
        self.assertIn("probe", self.cli("doctor", code=2))
        config.write_text("version: 1\nname: a\npython: {probe: ./x.py, modules: [a]}\ncases: {one: 1}")
        self.assertIn("configuration", self.cli("doctor", code=2))

    def test_compiler_optional_only_for_explicit_js(self):
        import undertow.javascript as native
        self.history("api.mjs", "export function get() { return 0 }", "export function get() { return 1 }")
        compiler = Path(native.__file__).parent / "node_modules/typescript"
        config = self.repo / "undertow.yml"
        backup = self.work / "compiler"
        compiler.rename(backup)
        try:
            self.assertIn("npm ci", self.cli("init", code=1))
            config.write_text("version: 1\nname: get\njavascript: {module: ./api.mjs, export: get}\ncases: {a: []}")
            self.assertIn("Optional", self.cli("doctor"))
            self.cli("review", "--output", "saved")
            self.cli("export", "--evidence", "saved", "--expect", "base")
            config.write_text(config.read_text().replace("api.mjs", "api.ts"))
            self.assertIn("npm ci", self.cli("doctor", code=1))
        finally:
            backup.rename(compiler)

    def test_missing_pytest(self):
        import pytest
        package = Path(pytest.__file__).parent
        backup = self.work / "pytest"
        self.history()
        self.cli("init")
        package.rename(backup)
        try:
            self.assertIn("Optional", self.cli("doctor"))
            self.cli("review", "--output", "saved")
            args = ("export", "--evidence", "saved", "--expect", "head")
            self.cli(*args, "--draft-only")
            self.assertIn("Install pytest", self.cli(*args, code=1))
        finally:
            backup.rename(package)


if __name__ == "__main__":
    unittest.main()
