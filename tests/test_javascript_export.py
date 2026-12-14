"""Verify selected native findings against committed projects."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys

from fixtures import GitReviewTest
from native_runtime import TYPESCRIPT, requires_node, requires_typescript

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "actions/behavior-replay/javascript.py"
PROJECT = ROOT / "examples/javascript-replay/javascript"
QUERY = (PROJECT / "query.mjs").read_text()
CHANGED = QUERY.replace('?? "?page=2"', '?? ""')
TEST = "regression.test.mjs"


@requires_node
class NativeExport(GitReviewTest):
    def review(self, *options, expected=0):
        run = subprocess.run([sys.executable, "-IB", CLI, "--repo", self.worktree,
                              "--against", "HEAD^", "--output", self.output, *options],
                             cwd=self.directory, env=self.env, text=True, capture_output=True, timeout=90)
        self.assertEqual(run.returncode, expected, run.stderr + run.stdout)
        return run

    def query_project(self, head):
        self.comparison({"query.mjs": QUERY, "undertow.yml": (PROJECT / "undertow.yml").read_text()},
                        {"query.mjs": head})

    def verification(self):
        return json.loads((self.output / "verification.json").read_bytes())

    def test_head_setup_failure_cannot_verify_preserved_query(self):
        setup = 'if (process.env.NODE_TEST_CONTEXT) throw Error("broken setup");\n'
        self.query_project(setup + CHANGED)
        self.review("--expect", "base", expected=1)
        record = self.verification()
        self.assertFalse(record["verified"])
        self.assertEqual((record["base"], record["head"]), ("pass", "unavailable"))
        self.assertIn("setup", record["diagnostics"]["head"])
        self.assertFalse((self.output / TEST).exists())

    def test_valid_head_fails_only_at_the_preserved_query_assertion(self):
        self.query_project(CHANGED)
        self.review("--expect", "base")
        record = self.verification()
        self.assertTrue(record["verified"])
        self.assertEqual((record["base"], record["head"]), ("pass", "fail"))
        self.assertEqual(record["proofs"]["head"]["actual"], {"returned": ""})
        self.assertEqual(record["proofs"]["head"]["status"], "assertion_failed")
        finding, = self.read_report()["findings"]
        self.assertEqual(record["evidence_id"], finding["evidence_id"])
        for side, commit in (("base", self.base), ("head", self.head)):
            proof = record["proofs"][side]
            self.assertEqual(proof["revision"], commit)
            self.assertEqual(proof["evidence_id"], finding["evidence_id"])
            self.assertEqual(proof["draft_sha256"], hashlib.sha256((self.output / TEST).read_bytes()).hexdigest())

        for side, source, expected in (("base", QUERY, 0), ("head", CHANGED, 1)):
            root = self.directory / side
            root.mkdir()
            (root / "query.mjs").write_text(source)
            self.standalone(root, expected)

    @requires_typescript
    def test_typescript_head_test_runs_on_clean_emits_despite_stale_products(self):
        project = PROJECT.parent / "typescript"
        files = {p.name: p.read_text() for p in project.iterdir() if p.is_file()}
        files.update({"query.js": "throw Error('stale')", "dist/query.js": "throw Error('stale')",
                      "options.js": "export function fallback() {return 'stale'}"})
        self.comparison(files, {"options.ts": files["options.ts"].replace('"?page=2"', '""')})
        self.review("--expect", "head")
        record = self.verification()
        self.assertEqual((record["base"], record["head"]), ("fail", "pass"))
        self.assertEqual(record["proofs"]["base"]["actual"], {"returned": "?page=2"})
        for side, revision, expected in (("base", self.base, 1), ("head", self.head, 0)):
            root = self.directory / side
            root.mkdir()
            for source in ("query.ts", "options.ts"):
                (root / source).write_text(self.git("show", f"{revision}:{source}"))
            subprocess.run(["node", TYPESCRIPT.parent.parent / "bin/tsc", "--noCheck", "--target", "es2022",
                            "--module", "es2022", "--outDir", "emit", "query.ts", "options.ts"],
                           cwd=root, check=True, timeout=15)
            emit = root / "emit"
            (emit / "package.json").write_text('{"type":"module"}')
            self.standalone(emit, expected)

    def standalone(self, root, expected):
        (root / TEST).write_bytes((self.output / TEST).read_bytes())
        run = subprocess.run(["node", "--test", TEST], cwd=root, capture_output=True, text=True, timeout=10)
        self.assertEqual(run.returncode, expected, run.stdout + run.stderr)
        if expected:
            self.assertIn("ERR_ASSERTION", run.stdout + run.stderr)

    def test_explicit_finding_draft_and_verified_bytes_are_identical(self):
        config = {"version": 1, "name": "typed", "javascript": {"module": "./api.cjs", "export": "run"},
                  "cases": {"first": ["error"], "later": [None, {"__proto__": [True, "x"]}]}}
        source = """exports.run = (key, value) => {
  if (key === "error") throw new RangeError("message");
  return {value, key, count: 0};
};"""
        change = source.replace('throw new RangeError("message")', 'return Promise.reject(new RangeError())')
        change = change.replace("count: 0", "count: false")
        self.comparison({"api.cjs": source, "undertow.yml": json.dumps(config)}, {"api.cjs": change})
        refused = self.review("--expect", "head", expected=1)
        self.assertIn("--finding", refused.stderr)
        self.assertFalse((self.output / TEST).exists())
        first, later = self.read_report()["findings"]
        options = ("--expect", "head", "--finding", later["evidence_id"])
        self.output = self.directory / "draft"
        self.review(*options, "--draft-only")
        self.assertFalse((self.output / "verification.json").exists())
        self.assertFalse((self.output / TEST).exists())
        draft = (self.output / "draft.test.mjs").read_bytes()
        self.output = self.directory / "verified"
        self.review(*options)
        self.assertEqual((self.output / TEST).read_bytes(), draft)
        record = self.verification()
        self.assertEqual(record["evidence_id"], later["evidence_id"])
        self.assertEqual(record["expect"], "head")
        self.assertIs(type(record["proofs"]["base"]["actual"]["returned"]["count"]), int)
        self.standalone(self.worktree, 0)
        (self.worktree / "api.cjs").write_text(source)
        self.standalone(self.worktree, 1)
        self.output = self.directory / "error"
        self.review("--expect", "base", "--finding", first["evidence_id"])
        self.assertEqual(self.verification()["proofs"]["head"]["actual"], {"raised": "reject:RangeError"})
        self.standalone(self.worktree, 0)

    def test_mismatch_must_reproduce_the_recorded_type(self):
        self.query_project(CHANGED.replace('options.query ?? ""', "process.env.NODE_TEST_CONTEXT ? false : 0"))
        run = self.review("--expect", "base", expected=1)
        record = self.verification()
        self.assertFalse(record["verified"])
        self.assertEqual(record["head"], "unavailable")
        self.assertIs(record["proofs"]["head"]["actual"]["returned"], False)
        self.assertFalse((self.output / TEST).exists())
        self.assertIn("recorded observation", run.stderr)

    def test_reordered_arguments_invalidate_selection_even_when_outputs_match(self):
        self.query_project(CHANGED)
        config = self.worktree / "undertow.yml"
        original = config.read_text().replace("empty: [{}]", "empty: [{opts: [{a: 0, b: 1}]}]")
        config.write_text(original)
        self.review()
        finding, = self.read_report()["findings"]
        config.write_text(original.replace("a: 0, b: 1", "b: 1, a: 0"))
        self.output = self.directory / "reordered"
        result = self.review("--expect", "base", "--finding", finding["evidence_id"], expected=1)
        self.assertIn("Unknown evidence ID", result.stderr)
        changed, = self.read_report()["findings"]
        self.assertNotEqual(changed["evidence_id"], finding["evidence_id"])
        self.assertFalse((self.output / TEST).exists())
        self.assertFalse((self.output / "verification.json").exists())

    def test_stale_selection_and_existing_destination_are_refused(self):
        self.query_project(CHANGED)
        self.review()
        finding, = self.read_report()["findings"]
        saved = self.output / TEST
        saved.write_bytes(b"prior test\n")
        self.review("--expect", "base", expected=2)
        self.assertEqual(saved.read_bytes(), b"prior test\n")
        self.assertFalse((self.output / "verification.json").exists())
        config = self.worktree / "undertow.yml"
        config.write_text(config.read_text().replace("empty: [{}]", "empty: [{key: 1}]"))
        self.output = self.directory / "edited"
        result = self.review("--expect", "base", "--finding", finding["evidence_id"], expected=1)
        self.assertIn("Unknown evidence ID", result.stderr)
        self.assertFalse((self.output / TEST).exists())
        self.assertFalse((self.output / "verification.json").exists())

    def test_unsupported_runner_is_explained_before_replay(self):
        result = self.review("--runner", "custom", "--expect", "head", expected=2)
        self.assertIn("node:test", result.stderr)
        self.assertFalse(self.output.exists())

    def test_chosen_rejection_runs_independently_without_checkout_state(self):
        source = """
import fs from "node:fs";
export async function run(input) {
  fs.writeFileSync("called", "once", {flag:"wx"});
  return input;
}
"""
        changed = source.replace("return input;", "throw new TypeError('private message');")
        config = {"version": 1, "name": "api", "javascript": {"module": "./api.mjs", "export": "run"},
                  "cases": {"one": [None]}}
        self.comparison({"api.mjs": source, "undertow.yml": json.dumps(config)}, {"api.mjs": changed})
        (self.worktree / "api.mjs").write_text("process.exit(9)")
        self.review("--expect", "head", "--runner", "node:test")
        self.assertFalse((self.worktree / "called").exists())
        record = self.verification()
        self.assertEqual(record["proofs"]["base"]["actual"], {"returned": None})
        self.assertEqual(record["head"], "pass")
        self.assertNotIn("private message", (self.output / TEST).read_text())
        for side, code, expected in (("base", source, 1), ("head", changed, 0)):
            root = self.directory / side
            root.mkdir()
            (root / "api.mjs").write_text(code)
            self.standalone(root, expected)
            self.assertEqual((root / "called").read_text(), "once")
