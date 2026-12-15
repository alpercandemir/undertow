"""Exercise Actions preparation from real, diverging Git histories."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

from fixtures import GitReviewTest

SRC = Path(__file__).resolve().parents[1] / "src"
PYTHON = {"undertow.yml": "version: 1\nname: fee\npython: {probe: ./probe.py, modules: [fee]}",
          "probe.py": "from fee import pay\ndef probe(x: int): return pay(x)",
          "fee.py": "raise AssertionError('must never import')"}
JS = {"undertow.yml": "version: 1\nname: fee\njavascript: {module: ./fee.js, export: pay}\ncases: {a: [5]}",
      "fee.js": "throw Error('must never import')"}


class ProjectSetup(GitReviewTest):
    def setup_job(self, base, changes, *, target=None, error=None, requirements=""):
        original = self.commit(base, "base")
        head = self.commit(changes, "head")
        self.git("switch", "--quiet", "--detach", original)
        tip = self.commit(target or {"notes": "advanced"}, "target")
        (self.worktree / "requirements.txt").write_text("dirty checkout")
        run = subprocess.run([sys.executable, "-PB", "-m", "undertow.project"],
                             env=dict(self.env, PYTHONPATH=str(SRC), HEAD_SHA=head,
                                      REQUIREMENTS=requirements, UNDERTOW_SETUP=str(self.output)),
                             cwd=self.worktree, capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, int(bool(error)), run.stdout + run.stderr)
        data = (self.output / "environment.json").read_text()
        summary = (self.output / "summary.md").read_text()
        self.assertNotIn("PRIVATE", run.stdout + run.stderr + summary + data)
        result = json.loads(data)
        self.assertEqual((result["target"], result["base"]["revision"], result["head"]["revision"]),
                         (tip, original, head))
        for side in ("base", "head"):
            self.assertGreaterEqual(result[side]["seconds"], 0)
        if error:
            self.assertIn(error, summary)
            self.assertIn("unavailable", summary)
        return result

    def test_ambiguous_head_prevents_either_install(self):
        result = self.setup_job({**PYTHON, "requirements.txt": "six==1.17.0"},
                                {"other/pyproject.toml": ""}, error="Ambiguous")
        self.assertEqual(result["base"]["status"], "skipped")
        self.assertEqual(result["head"]["layout"], "unresolved")
        self.assertNotIn("manifest differs", (self.output / "summary.md").read_text())
        self.assertFalse((self.output / result["base"]["revision"]).exists())

    def test_conflicting_versions(self):
        self.setup_job(PYTHON, {"requirements.txt": "six==1.16.0\nSix==1.17.0"}, error="Conflicting")

    def test_dynamic_project_is_never_built(self):
        self.setup_job(PYTHON, {"pyproject.toml": '[project]\ndynamic=["dependencies"]'},
                       error="static")

    def test_unreviewed_policy_changes_cannot_select_a_root(self):
        self.setup_job(PYTHON, {"undertow-setup.toml": 'root = "other"'}, error="policy")

    def test_target_can_select_one_project_without_node(self):
        result = self.setup_job({**PYTHON, "other/requirements.txt": "--extra-index-url PRIVATE",
                                 "api/pyproject.toml": '[project]\ndependencies=[]',
                                 "api/fee.py": "raise AssertionError()"},
                                {"api/fee.py": "raise RuntimeError()"},
                                target={"undertow-setup.toml": 'root="api"'})
        self.assertEqual(result["head"]["layout"], "pyproject")
        self.assertEqual(result["base"]["root_sha256"], hashlib.sha256(b"api").hexdigest())
        self.assertNotIn("node", result["base"])

    def test_unsafe_requirement_is_not_an_installer_argument_or_diagnostic(self):
        self.setup_job(PYTHON, {"requirements.txt": "--index-url https://PRIVATE@example.invalid"},
                       error="Unsupported dependency")

    def test_legacy_target_file_is_used_on_both_sides(self):
        result = self.setup_job(PYTHON, {"extras.txt": "PRIVATE"},
                                target={"extras.txt": "# reviewed", ".github/workflows/undertow.yml":
                                        "jobs: {review: {with: {requirements: extras.txt}}}"},
                                requirements="extras.txt")
        self.assertEqual(result["head"]["manifest_sha256"], result["base"]["manifest_sha256"])

    def test_both_python_manifests_require_review(self):
        self.setup_job(PYTHON, {"requirements.txt": "", "pyproject.toml": "[project]"},
                       error="Conflicting")

    def test_service_configuration_is_not_silently_ignored(self):
        self.setup_job({**PYTHON, "undertow-setup.toml": 'services=["PRIVATE"]'},
                       {"fee.py": ""}, error="Unsupported setup")

    def test_lock_required(self):
        self.setup_job(JS, {"package.json": "{}"}, error="Expected both")

    def test_npm_workspace_rejected(self):
        self.setup_job(JS, {"package.json": '{"workspaces":["PRIVATE"]}',
                            "package-lock.json": '{"lockfileVersion":3,"packages":{"":{}}}'},
                       error="workspace")

    def test_inconsistent_npm_pair(self):
        self.setup_job(JS, {"package.json": '{"dependencies":{"foo":"1"}}',
                            "package-lock.json": '{"lockfileVersion":3,"packages":{"":{}}}'},
                       error="Conflicting")

    def test_npm_registry_cannot_be_redirected(self):
        lock = (SRC.parent / "tests/data/locked/package-lock.json").read_text()
        self.setup_job(JS, {"package.json": '{"dependencies":{"is-number":"7.0.0"}}',
                            "package-lock.json": lock.replace("registry.npmjs.org", "PRIVATE")},
                       error="public npm")

    def test_isolated_offline_installer(self):
        # Real runner boundary with no network. Simulate npm failing after printing a private input.
        tools = self.directory / "tools"
        tools.mkdir()
        for name, script in {
            "node": "echo v24.24.0",
            "npm": """if [ "$1" = --version ]; then echo 11.0.0; exit 0; fi
echo PRIVATE >&2
test -z "$SECRET" && test ! -e fee.js && touch isolated
exit 1""",
        }.items():
            path = tools / name
            path.write_text("#!/bin/sh\n" + script)
            path.chmod(0o755)
        self.env.update(PATH=str(tools) + ":" + self.env["PATH"], SECRET="PRIVATE")
        files = {path.name: path.read_text() for path in (SRC.parent / "tests/data/locked").glob("*.json")}
        result = self.setup_job({**JS, **files}, {"fee.js": ""}, error="Installation failed")
        for side in ("base", "head"):
            self.assertTrue((self.output / result[side]["revision"] / "isolated").exists())

    def test_no_node_available(self):
        import shutil
        tools = self.directory / "git-only"
        tools.mkdir()
        (tools / "git").symlink_to(shutil.which("git"))
        self.env["PATH"] = str(tools)
        self.setup_job(JS, {"fee.js": ""}, error="tool unavailable")

    def test_unsafe_symlink_manifest_is_not_followed(self):
        (self.worktree / "requirements.txt").symlink_to("other")
        self.setup_job({**PYTHON, "other": "PRIVATE"}, {"fee.py": ""}, error="regular project file")

    def test_python_without_node_or_installer(self):
        import shutil
        tools = self.directory / "git-only"
        tools.mkdir()
        (tools / "git").symlink_to(shutil.which("git"))
        self.env["PATH"] = str(tools)
        record = self.setup_job(PYTHON, {"fee.py": ""})
        self.assertEqual(record["base"]["layout"], "dependency-free")
        self.assertEqual(record["head"]["packages"], [])

    def test_private_registry_policy_stops_before_install(self):
        self.setup_job(JS, {".npmrc": "registry=PRIVATE"}, error="Unsupported npm policy")

    def test_unsupported_runtime_constraint(self):
        self.setup_job(PYTHON, {"pyproject.toml": '[project]\nrequires-python=">=99"'},
                       error="Conflicting Python runtime")

    def test_caller_cannot_redirect_target_requirements(self):
        self.setup_job({**PYTHON, "pins.txt": "", ".github/workflows/undertow.yml":
                        "jobs: {review: {with: {requirements: pins.txt}}}"},
                       {"fee.py": ""}, requirements="other.txt", target={"other.txt": "# PRIVATE"},
                       error="target caller")

    def test_changed_npm_lock_does_not_fall_back_to_online_resolution(self):
        self.setup_job(JS, {"package.json": '{"dependencies":{"foo":"1"}}',
                            "package-lock.json": '{"lockfileVersion":3,"packages":{"":{"dependencies":{"foo":"1"}}}}'},
                       error="Incomplete npm lock")

    def test_root_paths_stay_out_of_published_metadata(self):
        self.setup_job({**PYTHON, "PRIVATE/fee.py": "", "PRIVATE/requirements.txt": ""},
                       {"PRIVATE/fee.py": "# changed"})

    def test_unavailable_optional_package_cannot_be_claimed_as_installed(self):
        manifest = {"optionalDependencies": {"is-number": "7.0.0"}}
        lock = json.loads((SRC.parent / "tests/data/locked/package-lock.json").read_bytes())
        lock["packages"][""] = manifest
        lock["packages"]["node_modules/is-number"].update(optional=True, os=["unsupported-platform"])
        self.setup_job(JS, {"package.json": json.dumps(manifest), "package-lock.json": json.dumps(lock)},
                       error="Unsupported npm")
