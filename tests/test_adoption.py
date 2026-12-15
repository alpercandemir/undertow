"""Select an authenticated review, verify in new snapshots and inspect the only delivery."""
import json
import re
import subprocess
import sys

import test_automatic
import test_decision
from undertow import decision
from undertow.feedback import digest
from undertow.publication import encode

ROOT = test_automatic.ROOT
EXISTING = "def test_control(): assert True\n"


class AdoptionFixture(test_decision.DecisionFixture):
    def payment(self):
        fixture = ROOT / "tests/data/payment"
        source = "def calculate_fee(amount): return 0 if amount >= 100 else 5"
        self.history({"payment.py": source, "tests/test_existing.py": EXISTING},
                     {"payment.py": source.replace(">=", ">")},
                     {p.name: p.read_text() for p in fixture.glob("undertow*")})
        self.job()
        return re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[0]

    def verify(self, reference, choice, name="manual", success=True):
        env, fetch = self.inputs(reference, choice)
        code, body, selected = decision.decide(env, self.api, fetch)
        self.assertEqual(code, 0, body)
        root = self.directory / name
        root.mkdir()
        (root / "request.json").write_bytes(encode(selected.binding))
        (root / "review.zip").write_bytes(selected.archive)
        env = dict(self.env, PYTHONPATH=str(ROOT / "src"), RUNNER_TEMP=str(root),
                   GITHUB_STEP_SUMMARY=str(root / "summary"), GITHUB_OUTPUT=str(root / "outputs"))
        proc = subprocess.run([sys.executable, "-PB", "-m", "undertow.adoption"], env=env,
                              cwd=self.worktree, capture_output=True, text=True, timeout=90)
        summary = (root / "summary").read_text() if (root / "summary").exists() else ""
        self.assertEqual(proc.returncode, 0 if success else 1, proc.stdout + proc.stderr + summary)
        self.assertNotIn("PRIVATE", proc.stdout + proc.stderr + summary)
        self.assertTrue((self.review / "report.json").exists())
        self.stage = root / "proposal"
        if not success:
            self.assertFalse(self.stage.exists())
            return summary
        self.assertEqual({p.name for p in self.stage.iterdir()}, {"test.txt", "proof.json"})
        self.data_bytes = (self.stage / "test.txt").read_bytes()
        return json.loads((self.stage / "proof.json").read_bytes())


class Adoption(AdoptionFixture):
    def test_payment_only_the_selected_file_and_both_proofs(self):
        reference = self.payment()
        proof = self.verify(reference, "base")
        self.assertRegex(proof["path"], r"^tests/test_payment_calculate_fee_[0-9a-f]{12}\.py$")
        self.assertNotIn(b"CASES", self.data_bytes)
        self.assertIn(b"probe(100)", self.data_bytes)
        self.assertIn(b"expected = 0", self.data_bytes)
        self.assertNotIn(b"expected = 5", self.data_bytes)
        for key in ("isolated", "placement"):
            self.assertEqual(proof[key]["base"]["status"], "pass")
            self.assertEqual(proof[key]["head"]["actual"], {"returned": 5})
            for side in ("base", "head"):
                self.assertEqual(proof[key][side]["draft_sha256"], digest(self.data_bytes))
        self.assertEqual(self.mutations, ["POST"])

    def test_normal_collection_and_setup_must_run_the_selected_test(self):
        self.history({"price.py": "def fee(x: bool): return 0", "tests/test_old.py": EXISTING,
                      "pytest.ini": "[pytest]\npython_files = test_old.py\n"},
                     {"price.py": "def fee(x: bool): return False"})
        self.job()
        reference = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[1]
        self.verify(reference, "head", success=False)

    @test_automatic.requires_node
    @test_automatic.requires_typescript
    def test_native_placement_and_clean_typescript_imports(self):
        source = 'import { rate } from "./rate.js"; export function fee(x: number) { return x >= 100 ? rate : 5 }'
        self.history({"api.ts": source, "rate.ts": "export const rate = 0",
                      "tests/basic.test.mjs": 'import test from "node:test"; test("old", () => {});',
                      "tsconfig.json": json.dumps({"compilerOptions": {"target": "es2022", "module": "es2022",
                                                                    "outDir": "dist", "rootDir": ".", "noCheck": True}})},
                     {"api.ts": source.replace(">=", ">")})
        self.job()
        reference = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[0]
        proof = self.verify(reference, "head")
        self.assertRegex(proof["path"], r"^tests/api_fee_[0-9a-f]{12}\.test\.mjs$")
        self.assertIn(b"./dist/api.js", self.data_bytes)
        self.assertEqual(proof["placement"]["base"]["actual"], {"returned": 0})
        self.assertEqual(proof["placement"]["head"]["status"], "pass")

    @test_automatic.requires_node
    @test_automatic.requires_typescript
    def test_javascript_zero_is_not_false_in_additional_group(self):
        source = "export function fee(x) { return x === 100 ? 0 : 5 }"
        self.history({"price.mjs": source, "test/old.test.mjs": 'import test from "node:test"; test("ok", () => {});',
                      "command.py": "print(1)"}, {"price.mjs": source.replace("? 0", "? false")},
                     {"undertow.yml": "version: 1\nname: tool\ncommand: [python3, ./command.py]\ncases: {one: 1}"})
        self.job()
        key = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[0]
        proof = self.verify(key, "base")
        self.assertIs(proof["placement"]["head"]["actual"]["returned"], False)

    def test_private_input_cannot_reach_a_test(self):
        self.history({"price.py": "def fee(x): return 0", "tests/test_old.py": EXISTING},
                     {"price.py": "def fee(x): return False"},
                     {"undertow.yml": "version: 1\nname: fees\npython: {probe: ./probe.py, modules: [price]}",
                      "probe.py": 'from price import fee\nCASES={"ok": "not-public"}\ndef probe(x): return fee(x)'})
        self.job()
        ref = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[0]
        self.assertNotIn("not-public", self.verify(ref, "base", success=False))

    def test_auto_second_choice_reproduces_the_recorded_types(self):
        self.history({"price.py": "def fee(x: bool): return 0", "tests/test_old.py": EXISTING},
                     {"price.py": "def fee(x: bool): return False"})
        self.job()
        key = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[1]
        result = self.verify(key, "head")
        self.assertIn(b"expected = False", self.data_bytes)
        self.assertIn(b"probe(True)", self.data_bytes)
        self.assertIs(type(result["placement"]["base"]["actual"]["returned"]), int)

    def test_placement_never_reuses_an_existing_or_reserved_name(self):
        from undertow.proposal import placement
        from types import SimpleNamespace
        from pathlib import Path
        group = {"adapter": "python", "call": ["payment", "fee"]}
        choice = {"finding": {"evidence_id": "f" * 64}}
        regular = (b"100644", "blob", 1)
        link = (b"120000", "link", 1)
        path = "tests/test_payment_fee_ffffffffffff.py"
        for name, mode in [("test/test_other.py", regular), ("Tests/test_old.py", regular),
                           (path, regular), (path.upper(), regular), (path + "/keep", regular),
                           ("tests/test_undertow_regression.py", regular), ("tests/other", link),
                           ("regression.test.mjs", regular), ("tests", link)]:
            files = {Path("tests/test_old.py"): regular, Path(name): mode}
            tree = SimpleNamespace(files=files, read=lambda p: EXISTING.encode())
            with self.subTest(path=name), self.assertRaises(ValueError):
                placement(tree, group, choice)

    def test_no_test_directory_or_unsupported_framework(self):
        self.history({"price.py": "def fee(x: bool): return 0", "tests/test_old.py": "import unittest\n"},
                     {"price.py": "def fee(x: bool): return False"})
        self.job()
        ref = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[0]
        self.verify(ref, "base", success=False)

    def test_changed_target_probe_cannot_reuse_the_receipt(self):
        key = self.payment()
        (self.worktree / "undertow_probe.py").write_text("raise RuntimeError('PRIVATE')")
        self.verify(key, "base", success=False)

    def test_placement_rejects_skips_unrelated_assertions_edits_and_wrong_types(self):
        for index, hook in enumerate((
                "import pytest\n@pytest.fixture(autouse=True)\ndef setup(): pytest.skip('PRIVATE')",
                "def pytest_runtest_setup(item): raise AssertionError('PRIVATE')",
                "def pytest_runtest_teardown(item): item.path.write_text('changed')",
                "def pytest_runtest_setup(item): item.module.probe = lambda value: False")):
            with self.subTest(index=index):
                self.history({"example": str(index), "price.py": "def fee(x: bool): return 0", "tests/test_old.py": EXISTING},
                             {"price.py": "def fee(x: bool): return 5", "tests/conftest.py": hook}, {"note": str(index)})
                self.job(name=f"review-{index}")
                self.comments.clear()
                self.run["status"] = "in_progress"
                ref = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[0]
                self.verify(ref, "base", name=f"verify-{index}", success=False)
