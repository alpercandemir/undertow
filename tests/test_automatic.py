"""Actions boundary tests on disposable histories with an independently advanced target."""

import json
from pathlib import Path
import subprocess
import sys

from fixtures import GitReviewTest
from native_runtime import requires_node, requires_typescript

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class Automatic(GitReviewTest):
    def history(self, before, after, target=None):
        self.base = self.commit(before, "base")
        self.head = self.commit(after, "head")
        self.git("switch", "-q", "--detach", self.base)
        self.target = self.commit(target or {"note": "reviewed"}, "advance")

    def job(self, command="review", expected=0, name="run"):
        root = self.directory / name
        root.mkdir()
        env = dict(self.env, PYTHONPATH=str(ROOT / "src"), RUNNER_TEMP=str(root),
                   GITHUB_STEP_SUMMARY=str(root / "summary"), GITHUB_OUTPUT=str(root / "outputs"),
                   HEAD_SHA=self.head)
        run = subprocess.run([sys.executable, "-PB", "-m", "undertow.actions", command],
                             env=env, cwd=self.worktree, capture_output=True, text=True, timeout=90)
        summary = (root / "summary").read_text() if (root / "summary").exists() else ""
        self.assertEqual(run.returncode, expected, run.stderr + run.stdout + summary)
        self.assertNotIn("PRIVATE", summary + run.stdout + run.stderr)
        self.review = root / "undertow-review"
        if (self.review / "plan.json").exists():
            return json.loads((self.review / "plan.json").read_bytes())
        return summary

    @requires_node
    @requires_typescript
    def test_native_options_and_multiple_targets(self):
        source = """export function zoom(x: number) { return x >= 27 }
export function query(o?: {q?: string}) { return o === undefined ? 'default' : o.q ?? 'fallback' }
"""
        self.history({"api.ts": source}, {"api.ts": source.replace("'fallback'", "''")})
        result = self.job()
        self.assertEqual(result["status"], "observed_difference")
        group, = result["plan"]["groups"]
        self.assertEqual(group["target"], "api.ts::query")
        self.assertEqual([c["input"] for c in group["cases"]][:2], [[], [{}]])
        self.assertEqual(result["coverage"]["counts"]["confirmed_difference"], 1)

    @requires_node
    @requires_typescript
    def test_overlap_preserves_typed_values_names_order_and_both_sources(self):
        source = "export function count(x) { return x === 0 ? 1 : 2 }"
        config = """version: 1
name: count
javascript: {module: ./api.mjs, export: count}
cases:
  auto_1: [false]
  match: [0]
  omitted: []
  empty: [{}]
  first: [{nested: {b: 0, a: 1}}]
  second: [{nested: {a: 1, b: 0}}]
"""
        self.history({"api.mjs": source}, {"api.mjs": source.replace("? 1", "? 3"),
                                           "undertow.yml": "invalid"}, {"undertow.yml": config})
        result = self.job()
        plan = result["plan"]
        self.assertEqual(plan["target"], self.target)
        configured, automatic = plan["groups"]
        self.assertEqual(configured["cases"][1]["sources"], ["configured", "automatic"])
        self.assertIs(configured["cases"][0]["input"][0], False)
        self.assertEqual(configured["cases"][0]["sources"], ["configured"])
        self.assertEqual([c["input"] for c in automatic["cases"]], [[-1], [1]])
        self.assertEqual(result["coverage"]["comparable"], 8)
        self.assertEqual(result["coverage"]["counts"]["confirmed_difference"], 1)
        self.assertEqual(result["plan_sha256"], self.job(name="repeat")["plan_sha256"])

    def test_forwarding_probe_overlap_is_limited_to_reviewed_invocations(self):
        source = "def rate(x: int): return x <= -5"
        config = "version: 1\nname: policy\npython: {probe: ./probe.py, modules: [api]}"
        probe = "from api import rate\nCASES={'zero':0, 'boundary':-5}\ndef probe(x): return rate(x)"
        self.history({"api.py": source}, {"api.py": source.replace("<=", "<"), "probe.py": "PRIVATE"},
                     {"undertow.yml": config, "probe.py": probe})
        result = self.job()
        self.assertEqual(result["coverage"]["planned"], 4)
        configured, automatic = result["plan"]["groups"]
        self.assertEqual(configured["cases"][1]["sources"], ["configured", "automatic"])
        self.assertEqual([case["input"] for case in automatic["cases"]], [-6, -4])

    def test_http_body_stays_private_and_does_not_disable_python(self):
        example = ROOT / "examples/http-replay"
        source = "def limit(x: int): return x < 7"
        self.history({"orders.py": (example / "orders.py").read_text(), "limit.py": source},
                     {"limit.py": source.replace("<", "<=")},
                     {"undertow.yml": (example / "undertow.yml").read_text()})
        result = self.job()
        self.assertEqual(result["coverage"]["comparable"], 4)
        for path in self.review.rglob("*"):
            if path.is_file():
                self.assertNotIn("tea", path.read_text())

    def test_changed_declarations_without_imports_with_explicit_limits(self):
        marker = self.directory / "must-not-exist"
        source = f"open({str(marker)!r}, 'w').close()\n"
        source += "def flag(enabled: bool): return enabled\ndef hidden(a, b): return a\n"
        source += "def label(text: str): return text == 'ok'\n"
        source += "def amount(n: int): return n\ndef amount(n: int): return n\n"
        source += "".join(f"def score{i}(x: int): return x\n" for i in range(6))
        self.history({"api.py": source}, {"api.py": source.replace("return ", "return not ")})
        plan = self.discover()
        self.assertEqual((plan["changed"], plan["eligible"], plan["skipped"]), (10, 6, 4))
        self.assertEqual(plan["targets"][0]["reason"], "ambiguous declaration")
        first, second = plan["groups"][:2]
        self.assertEqual(first["target"], "api.py::flag")
        self.assertEqual([c["input"] for c in first["cases"]], [False, True])
        self.assertIn("ok", [c["input"] for c in second["cases"]])
        self.assertFalse(marker.exists())
        self.assertEqual(plan, self.discover())

    def discover(self):
        script = """
import json, tempfile, os
from pathlib import Path
from undertow import project, planning
data = project.context(os.environ["HEAD_SHA"])
with tempfile.TemporaryDirectory() as folder:
    print(json.dumps(planning.make(data, Path(folder), project.reviewed(data[0]))[0]))
"""
        return json.loads(subprocess.check_output([sys.executable, "-PB", "-c", script],
                          env=dict(self.env, PYTHONPATH=str(ROOT / "src"), HEAD_SHA=self.head),
                          cwd=self.worktree, timeout=15))

    def test_shadow_modules_and_rebindings_cannot_attribute_changes_to_other_sources(self):
        source = "def price(x: int): return x\n"
        self.history({"price.py": source, "src/price.py": source,
                      "items.py": source + "price = lambda x: x\n"},
                     {"price.py": source.replace("return x", "return x+1"),
                      "items.py": source.replace("return x", "return x+1") + "price = lambda x: x\n"})
        result = self.job()
        self.assertEqual(result["status"], "no_eligible_targets")
        self.assertEqual(result["plan"]["skipped"], 2)
        self.assertIsNone(result["coverage"]["percentage"])

    def test_ambiguous_installation_stops_before_replay(self):
        source = "def rate(x: int): return x"
        self.history({"a/requirements.txt": "", "b/requirements.txt": "", "a/rate.py": source},
                     {"a/rate.py": source + "+1"})
        self.assertIn("Ambiguous", self.job(expected=1))
        self.assertFalse(self.review.exists())

    def test_no_eligible_invalid_and_clean_are_distinct(self):
        self.history({"note": "before"}, {"note": "after"})
        result = self.job()
        self.assertEqual(result["status"], "no_eligible_targets")
        self.assertIsNone(result["coverage"]["percentage"])
        self.commit({"undertow.yml": "version: PRIVATE"}, "invalid configuration")
        self.assertIn("Invalid configuration", self.job(expected=1, name="invalid"))

    def test_unrelated_command_and_project_import_failure(self):
        source = "def rate(x: int): return x >= 87"
        self.history({"app.py": "print(1)", "api.py": source},
                     {"api.py": "import absent_module\n" + source.replace(">=", ">")},
                     {"undertow.yml": "version: 1\nname: rate\ncommand: [python3, ./app.py]\ncases: {check: 0}"})
        result = self.job(expected=1)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["coverage"]["counts"], {"unchanged": 1, "unavailable": 3})
        self.assertTrue(result["partial"])

    def test_different_observer_and_changed_probe_bytes(self):
        source = "def rate(x: int): return x <= -5"
        probe = "from api import rate\nCASES={'point':-5}\ndef probe(x): return str(rate(x))"
        self.history({"api.py": source}, {"api.py": source.replace("<=", "<")},
                     {"undertow.yml": "version: 1\nname: rate\npython: {probe: ./probe.py, modules: [api]}",
                      "probe.py": probe})
        self.assertEqual(len(self.discover()["groups"]), 2)
        (self.worktree / "probe.py").write_text("PRIVATE")
        self.assertIn("Invalid configuration", self.job(expected=1))

    @requires_node
    @requires_typescript
    def test_native_safety_mixed_languages_and_order(self):
        marker = self.directory / "loaded"
        source = f'import fs from "node:fs"; fs.writeFileSync({json.dumps(str(marker))}, "x");\n'
        source += "export function run(x) {return x >= 88}\n"
        ts = "export function a(x: number): number; export function a(x: number) {return x}"
        py = "def price(x: float): return x <= 2.75"
        self.history({"z.mjs": source, "a.ts": ts, "b.py": py},
                     {"z.mjs": source.replace(">=", ">"), "a.ts": ts.replace("return x", "return x+1"),
                      "b.py": py.replace("<=", "<")})
        plan = self.discover()
        self.assertFalse(marker.exists())
        self.assertEqual([t["target"] for t in plan["targets"]], ["a.ts::a", "b.py::price", "z.mjs::run"])
        self.assertEqual(plan["targets"][0]["reason"], "ambiguous declaration")
        result = self.job()
        self.assertEqual(result["coverage"]["counts"], {"unchanged": 4, "confirmed_difference": 2})
        self.assertTrue(result["partial"])

    @requires_node
    @requires_typescript
    def test_malformed_source_and_file_limits_are_auditable(self):
        self.history({f"src/{n:02}.ts": "export function f() {}" for n in range(13)},
                     {f"src/{n:02}.ts": "export function f( {{" for n in range(13)})
        result = self.job()
        self.assertEqual(result["status"], "no_eligible_targets")
        files = result["plan"]["excluded_files"]
        self.assertEqual(len(files), 13)
        self.assertEqual(sum(f["reason"] == "file limit" for f in files), 1)

    def test_unconfirmed_is_counted_and_never_reported_as_a_match(self):
        source = """from pathlib import Path
def ticket(x: int):
    path = Path("seen")
    if x == 0: path.touch()
    return x
"""
        self.history({"ticket.py": source}, {"ticket.py": source.replace("return x", "return 7 if x == 1 and path.exists() else x")})
        result = self.job(expected=1)
        self.assertEqual(result["coverage"]["counts"], {"unchanged": 3, "unconfirmed": 1})
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("1 unconfirmed", (self.review / "summary.md").read_text())

    @requires_node
    @requires_typescript
    def test_native_later_target_cannot_bypass_environment_validation(self):
        source = "export function change() {return true}"
        self.history({"a/api.mjs": source, "z.mjs": source, "a/package.json": "{}",
                      "a/package-lock.json": '{"lockfileVersion":3,"packages":{"":{}}}'},
                     {"a/api.mjs": source.replace("true", "false"), "z.mjs": source.replace("true", "false")})
        summary = self.job(expected=1)
        self.assertIn("selected root", summary)
        self.assertFalse(self.review.exists())

    @requires_node
    @requires_typescript
    def test_native_diagnostics_record_parser_and_exclusion_reason_without_project_setup(self):
        self.history({"api.ts": "export function pick() {return 0}"},
                     {"api.ts": "export function pick(x { return x"})
        result = self.job()
        self.assertIn("invalid declaration", (self.review / "summary.md").read_text())
        self.assertEqual(result["plan"]["parser"]["typescript"], "5.9.3")
        self.assertRegex(result["plan"]["parser"]["node"], "^v(24|26)[.]")

    def test_ambiguous_reviewed_probe_fails_before_project_execution(self):
        config = "version: 1\nname: stock\npython: {probe: ./probe.py, modules: [api]}"
        probe = "from api import stock\ndef probe(x: int): return stock(x)\ndef probe(y: int): return stock(y)"
        self.history({"api.py": "def stock(x: int): return x"},
                     {"api.py": "def stock(x: int): return x or False"},
                     {"undertow.yml": config, "probe.py": probe})
        self.assertIn("Invalid configuration", self.job(expected=1))
        self.assertFalse(self.review.exists())

    @requires_node
    @requires_typescript
    def test_native_does_not_call_a_typed_callback_with_zero(self):
        source = "export function check(callback: () => boolean) { return callback() }"
        self.history({"api.ts": source}, {"api.ts": source.replace("return ", "return !")})
        plan = self.discover()
        self.assertEqual(plan["eligible"], 0)
        self.assertIn("type", plan["targets"][0]["reason"])


class FeedbackArchive(GitReviewTest):
    history = Automatic.history
    job = Automatic.job

    def preview(self, kind="review"):
        import io
        import zipfile
        from undertow.publication import preview
        directory = self.review if kind == "review" else self.review.parent / "undertow-setup"
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for path in directory.rglob("*"):
                if path.name == "summary.md" and path.parent != directory:
                    continue
                if path.is_file() and path.name in ("plan.json", "summary.md", "environment.json",
                                                    "review.json", "report.json"):
                    archive.write(path, path.relative_to(directory))
        return preview(data.getvalue(), kind, self.target, self.base, self.head, "local")

    def test_all_groups_bound_to_pair_and_receipts_even_when_first_matches(self):
        source = "def fee(x: int): return 0 if x >= 100 else 5"
        self.history({"api.py": source, "run.py": "print('PRIVATE')"},
                     {"api.py": source.replace(">=", ">")},
                     {"undertow.yml": "version: 1\nname: task\ncommand: [python3, ./run.py]\ncases: {one: 0}"})
        self.job()
        body = self.preview()
        self.assertIn("number 5", body)
        self.assertIn("4 comparable", body)
        self.assertNotIn("PRIVATE", body)
        path = self.review / "additional/1/report.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.preview()

    @requires_node
    @requires_typescript
    def test_native_mixed_provenance_keeps_omission_and_order(self):
        source = "export function query(o) { return o?.q ?? 'fallback' }"
        config = """version: 1
name: query
javascript: {module: ./api.mjs, export: query}
cases:
  omitted: []
  empty: [{}]
  ordered: [{nested: {b: false, a: 0}}]
"""
        self.history({"api.mjs": source}, {"api.mjs": source.replace("'fallback'", "''")},
                     {"undertow.yml": config})
        self.job()
        import html
        body = html.unescape(self.preview())
        for value in ("args []", "args [{}]", '{"b": false, "a": 0}', "configured", "automatic"):
            self.assertIn(value, body)

    def test_command_output_is_absent_from_both_review_surfaces(self):
        self.history({"demo.py": "print('PRIVATE')"}, {"demo.py": "print('PRIVATE_2')"},
                     {"undertow.yml": "version: 1\nname: command\ncommand: [python3, ./demo.py]\ncases: {check: 0}"})
        self.job()
        body = self.preview()
        self.assertIn("exit 0", body)
        self.assertNotIn("PRIVATE", body)

    def test_http_status_only_and_public_input_reference(self):
        example = ROOT / "examples/http-replay"
        source = (example / "orders.py").read_text()
        self.history({"orders.py": source}, {"orders.py": source.replace("201", "202")},
                     {"undertow.yml": (example / "undertow.yml").read_text()})
        self.job()
        body = self.preview()
        self.assertIn("201", body)
        self.assertNotIn("tea", body)

    def test_no_target(self):
        self.history({"note": "start"}, {"note": "after"})
        self.job()
        self.assertEqual(self.preview(), "")

    def test_setup_diagnostic(self):
        self.history({"fee.py": "def fee(x: int): return x"},
                     {"fee.py": "def fee(x: int): return x+1", "requirements.txt": "PRIVATE"})
        self.job(name="broken", expected=1)
        text = self.preview("setup")
        self.assertIn("failed on head", text)
        self.assertNotIn("PRIVATE", text)

    def test_rehashed_plan_with_forged_provenance_is_refused(self):
        from undertow.publication import digest, encode
        self.history({"api.py": "def f(x: int): return x >= 50"},
                     {"api.py": "def f(x: int): return x > 50"})
        self.job()
        path = self.review / "plan.json"
        index = json.loads(path.read_bytes())
        index["plan"]["groups"][0]["cases"][0]["sources"] = ["configured"]
        index["plan_sha256"] = digest(encode(index["plan"]))
        path.write_bytes(encode(index))
        with self.assertRaises(ValueError):
            self.preview()
