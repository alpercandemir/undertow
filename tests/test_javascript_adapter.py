"""Call the native adapter across the public v1 file boundary."""

import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from native_runtime import requires_node, requires_typescript

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.protocol import Adapter, ProtocolError
from undertow.reports import fingerprint

WORKER = ROOT / "src/undertow/javascript/worker.py"
COMMAND = [sys.executable, "-IB", WORKER]


@requires_node
class NativeAdapter(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.adapter = Adapter(COMMAND)

    def execute(self, filename, source, cases, name="query", **settings):
        (self.project / filename).write_text(source)
        definition = {"version": 1, "javascript": {"module": "./" + filename, "export": name}, **settings}
        result = self.adapter.call("execute", snapshot=self.project, revision="b" * 40,
                                   scenario={"id": "review", "definition": definition},
                                   cases=[{"id": key, "input": value} for key, value in cases.items()])
        return {item["id"]: item["outcome"] for item in result["cases"]}

    def test_application_rejection_is_an_observation(self):
        source = (ROOT / "examples/javascript-replay/javascript/query.mjs").read_text()
        outcomes = self.execute("query.mjs", source, {"omitted": [], "empty": [{}], "rejected": [None]})
        self.assertEqual(outcomes, {"omitted": {"returned": "?page=2"}, "empty": {"returned": "?page=2"},
                                    "rejected": {"raised": "reject:TypeError"}})

    def test_commonjs_observes_sync_throws_and_promises_without_logs(self):
        source = """
module.exports = { call(mode, ...rest) {
  console.log('{"returned":"fake"}');
  console.error("application log");
  if (mode === "throw") throw new RangeError("private");
  if (mode === "reject") return Promise.reject(new RangeError("private"));
  if (mode === "later") return Promise.resolve(false);
  if (mode === "exit") process.exit(0);
  return rest;
}};
"""
        typed = [False, 0, 1.25, None, "text", {"nested": [True]}]
        outcomes = self.execute("api.cjs", source, {"sync": ["echo", *typed], "throw": ["throw"],
                                                   "reject": ["reject"], "async": ["later"], "exit": ["exit"]}, "call")
        self.assertEqual(json.dumps(outcomes["sync"]), json.dumps({"returned": typed}))
        self.assertEqual(outcomes["throw"], {"raised": "throw:RangeError"})
        self.assertEqual(outcomes["reject"], {"raised": "reject:RangeError"})
        self.assertIs(outcomes["async"]["returned"], False)
        self.assertIn("unavailable", outcomes["exit"])

    def test_modules_must_resolve_inside_revision(self):
        outside = Path(self.enterContext(tempfile.TemporaryDirectory())) / "other.cjs"
        outside.write_text("exports.query = () => 99")
        (self.project / "link.cjs").symlink_to(outside)
        installed = self.project / "node_modules/other"
        installed.mkdir(parents=True)
        (installed / "index.js").write_text(outside.read_text())
        for filename, code in (
            ("api.cjs", "module.exports = require('other')"),
            ("api.cjs", "exports.query = () => require('./link.cjs').query()"),
            ("api.mjs", f"export {{query}} from '{outside.as_uri()}'"),
            ("api.mjs", "export async function query() { return import('./missing.mjs'); }"),
            ("api.js", "exports.query = () => require('missing')"),
            ("api.js", "throw new Error('load failure')"),
            ("api.js", "exports.query = 123"),
        ):
            with self.subTest(code=code):
                outcome = self.execute(filename, code, {"one": []})["one"]
                self.assertIn("unavailable", outcome)
                self.assertRegex(outcome["unavailable"], "module|export|snapshot")

    def test_unsupported_returns_never_compare_as_json(self):
        source = """
export function query(key) {
  const cyclic = {};
  cyclic.self = cyclic;
  const shared = { x: 1 };
  return {
    undefined: [undefined], nan: {n: NaN}, infinity: Infinity, bigint: 2n,
    unsafe: Number.MAX_SAFE_INTEGER + 1, negativeZero: -0, cyclic, sparse: Array(2),
    symbol: Symbol("value"), function: () => 1, date: new Date(), map: new Map(),
    key: { [Symbol()]: 1 }, custom: { toJSON() { return null; } },
    getter: { get x() { throw Error(); } }, text: "\\ud800",
    valid: [shared, shared, null, Number.MAX_SAFE_INTEGER]
  }[key];
}
"""
        keys = ("undefined nan infinity bigint unsafe negativeZero cyclic sparse symbol "
                "function date map key custom getter text valid").split()
        outcomes = self.execute("api.mjs", source, {key: [key] for key in keys})
        self.assertEqual(outcomes.pop("valid"), {"returned": [{"x": 1}, {"x": 1}, None, 2**53 - 1]})
        for name, outcome in outcomes.items():
            with self.subTest(name=name):
                self.assertIn("unsupported", outcome)

    @requires_typescript
    def test_same_native_cases_in_both_projects(self):
        cases = {"zero": [0], "false": [False], "async": ["later"], "throw": ["throw"],
                 "rejected": ["reject"], "invalid": ["undefined"], "timeout": ["pending"]}
        for suffix in ("mjs", "ts"):
            with self.subTest(suffix=suffix):
                source = (ROOT / f"examples/javascript-replay/runtime.{suffix}").read_text()
                outcomes = self.execute("runtime." + suffix, source, cases, "run", timeout_ms=500)
                self.assertIs(type(outcomes["zero"]["returned"]), int)
                self.assertEqual(outcomes["zero"]["returned"], 0)
                self.assertIs(outcomes["false"]["returned"], False)
                self.assertEqual(outcomes["async"], {"returned": 42})
                self.assertEqual(outcomes["throw"], {"raised": "throw:TypeError"})
                self.assertEqual(outcomes["rejected"], {"raised": "reject:TypeError"})
                self.assertIn("unsupported", outcomes["invalid"])
                self.assertIn("timeout", outcomes["timeout"]["unavailable"])

    def test_no_stale_javascript_or_symlinked_entry(self):
        (self.project / "api.ts").write_text("export function query() { return 1; }")
        (self.project / "actual.mjs").write_text("export function query() { return 2; }")
        (self.project / "alias.mjs").symlink_to("actual.mjs")
        for filename in ("api.js", "alias.mjs"):
            with self.subTest(filename=filename):
                outcome = self.execute(filename, "export function query() { return 3; }", {"stale": []})["stale"]
                self.assertIn("unavailable", outcome)

    def test_unsupported_node_rejected_before_application_launch(self):
        toolchain = Path(self.enterContext(tempfile.TemporaryDirectory()))
        node = toolchain / "node"
        node.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo v20.19.0; else exit 99; fi\n')
        node.chmod(0o755)
        with patch.dict(os.environ, PATH=str(toolchain)):
            with self.assertRaisesRegex(ProtocolError, "Node.js 24 or 26"):
                self.execute("query.js", "exports.query = () => 1", {"one": []})

    def test_isolated_cases_kill_children_after_success_crash_and_timeout(self):
        marker = self.project.parent / (self.project.name + "-child")
        self.addCleanup(marker.unlink, missing_ok=True)
        source = """
import { spawn } from "node:child_process";
import { existsSync, writeFileSync } from "node:fs";
let calls = 0;
export function query(marker, mode) {
  const before = [calls++, existsSync("stamp"), process.env.UNDERTOW_TEST_VAR ?? null];
  writeFileSync("stamp", "x");
  spawn(process.execPath, ["-e", "setTimeout(() => require('node:fs').writeFileSync(process.argv[1], 'x'), 900)",
                           marker], {stdio:"ignore"}).unref();
  if (mode === "hang") while (true) {}
  if (mode === "crash") process.exit(9);
  return before;
}
"""
        with patch.dict(os.environ, UNDERTOW_TEST_VAR="private"):
            outcomes = self.execute("query.mjs", source, {key: [str(marker), key] for key in
                                    ("first", "crash", "hang", "last")}, timeout_ms=500)
        self.assertEqual(outcomes["first"], {"returned": [0, False, None]})
        self.assertEqual(outcomes["last"], outcomes["first"])
        self.assertIn("unavailable", outcomes["crash"])
        self.assertIn("timeout", outcomes["hang"]["unavailable"])
        self.assertFalse((self.project / "stamp").exists())
        time.sleep(1.2)
        self.assertFalse(marker.exists())

    @requires_typescript
    def test_discovery_is_ordered_and_only_suggests_executable_sources(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for directory, n in ((base, 1), (self.project, 2)):
            for path in ("z.mjs", "a.ts", "a.js", "bad.cjs"):
                (directory / path).write_text(f"export function value() {{ return {n}; }}")
        adapter = Adapter([*COMMAND, "--base-tree", base])
        self.assertEqual(adapter.operations, {"execute", "discover", "generate", "verify"})
        for _ in range(2):
            plans = adapter.call("discover", revision="a" * 40, snapshot=self.project)["suggestions"]
            self.assertEqual([item["scenario"]["definition"]["javascript"]["module"] for item in plans],
                             ["./a.ts", "./z.mjs"])
            self.assertEqual(plans[0]["cases"], [{"id": "omitted", "input": []}])
        result = adapter.call("execute", revision="a" * 40, snapshot=self.project, **plans[0])
        self.assertEqual(result["cases"][0]["outcome"], {"returned": 2})

    def test_package_type_and_relative_imports_control_dot_js_loading(self):
        for kind, dependency, source in (
            ("module", "export const n = 1;", "import {n} from './lib.js'; export function query(){return n;}"),
            ("commonjs", "exports.n = 1;", "exports.query = () => require('./lib.js').n;"),
        ):
            with self.subTest(kind=kind):
                (self.project / "package.json").write_text(json.dumps({"type": kind}))
                (self.project / "lib.js").write_text(dependency)
                self.assertEqual(self.execute("index.js", source, {"ok": []}), {"ok": {"returned": 1}})

    def test_protocol_rejects_invalid_inputs_before_execution(self):
        for arguments in (None, {}, [2**53 + 1]):
            with self.subTest(arguments=arguments):
                with self.assertRaisesRegex(ProtocolError, "invalid_request.*cases.bad"):
                    self.execute("query.js", "process.exit(10)", {"bad": arguments})
        with self.assertRaisesRegex(ProtocolError, "invalid request"):
            self.adapter.call("generate")


@requires_node
class NativeProof(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.adapter = Adapter(COMMAND)
        self.finding = {
            "scenario": {"id": "query", "definition": {
                "version": 1, "javascript": {"module": "./query.mjs", "export": "query"}}},
            "case": {"id": "empty", "input": [{}]},
            "base": {"revision": "a" * 40, "observation": {"returned": "?page=2"}},
            "head": {"revision": "b" * 40, "observation": {"returned": ""}},
        }
        self.finding["evidence_id"] = fingerprint(self.finding)
        self.choice = {"side": "base", "finding": self.finding}

    def draft(self):
        result = self.adapter.call("generate", expectation=self.choice)
        self.assertEqual(result.keys(), {"draft", "evidence_id"})
        self.assertEqual(result["evidence_id"], self.finding["evidence_id"])
        return result["draft"]

    def verify(self, draft):
        return self.adapter.call("verify", snapshot=self.project, revision="b" * 40,
                                 expectation=self.choice, draft=draft)

    def test_edited_case_or_scenario_invalidates_evidence(self):
        self.assertEqual(self.adapter.operations, {"execute", "discover", "generate", "verify"})
        self.draft()
        for key, changes in (("scenario", {"id": "other"}), ("case", {"input": [False]}),
                             ("base", {"revision": "d" * 40}), ("head", {"observation": {"returned": 0}})):
            with self.subTest(key=key), patch.dict(self.finding[key], changes):
                with self.assertRaisesRegex(ProtocolError, "evidence ID"):
                    self.draft()

    def test_changed_text_or_assertion_id_cannot_run(self):
        draft = self.draft()
        for change in ({"source": draft["source"] + "\n"}, {"assertion_id": "elsewhere"},
                       {"source": draft["source"].replace("test(", "test.skip(")}):
            with self.subTest(key=next(iter(change))), self.assertRaisesRegex(ProtocolError, "Draft"):
                self.verify(draft | change)

    def test_runner_hooks_cannot_mask_the_recorded_mismatch(self):
        draft = self.draft()
        (self.project / "query.mjs").write_text("""
import {afterEach} from 'node:test';
afterEach(() => { throw Error("cleanup failed"); });
export function query() { return ""; }
""")
        with self.assertRaisesRegex(ProtocolError, "teardown|hook"):
            self.verify(draft)

    def test_no_proof_from_a_broken_or_skipped_run(self):
        draft = self.draft()
        for name, setup in (
            ("missing", 'try { await import("./missing.mjs"); } catch {}'),
            ("unrelated", 'import assert from "node:assert/strict"; assert.deepStrictEqual({returned:""}, {returned:"?page=2"});'),
            ("other test", 'import test from "node:test"; test("other", () => { throw Error(); });'),
            ("skip", 'import test from "node:test"; test.skip("ignored", () => {});'),
            ("after", 'import {after} from "node:test"; after(() => {throw Error("cleanup")});'),
            ("exit", 'process.exit(0);'),
        ):
            with self.subTest(name=name):
                (self.project / "query.mjs").write_text(setup + '\nexport function query() { return ""; }')
                with self.assertRaisesRegex(ProtocolError, "unavailable"):
                    self.verify(draft)
                self.assertEqual([p.name for p in self.project.iterdir()], ["query.mjs"])

    def test_timeout_cleans_up_runner_and_descendants(self):
        marker = self.project.parent / (self.project.name + "-runner")
        self.addCleanup(marker.unlink, missing_ok=True)
        self.finding["scenario"]["definition"]["timeout_ms"] = 600
        self.finding["evidence_id"] = fingerprint(self.finding)
        (self.project / "query.mjs").write_text("""
import {spawn} from "node:child_process";
export function query() {
  spawn(process.execPath, ["-e", 'setTimeout(() => require("fs").writeFileSync(process.argv[1], "late"), 900)',
                           MARKER], {stdio:"ignore"}).unref();
  return new Promise(() => {});
}
""".replace("MARKER", json.dumps(str(marker))))
        with self.assertRaisesRegex(ProtocolError, "timeout"):
            self.verify(self.draft())
        time.sleep(1.1)
        self.assertFalse(marker.exists())

    @requires_typescript
    def test_broken_build_cannot_verify_from_committed_javascript(self):
        self.finding["scenario"]["definition"]["javascript"]["module"] = "./query.ts"
        self.finding["evidence_id"] = fingerprint(self.finding)
        (self.project / "query.ts").write_text("export function query( {")
        (self.project / "query.js").write_text('export function query() {return "";}')
        with self.assertRaisesRegex(ProtocolError, "TypeScript build failed"):
            self.verify(self.draft())

    def test_late_failure_cannot_hide_behind_the_generated_assertion(self):
        draft = self.draft()
        for hook in ('setTimeout(() => { throw Error("late"); }, 80);',
                     'process.on("exit", () => {throw Error("at exit")});'):
            with self.subTest(hook=hook):
                (self.project / "query.mjs").write_text(hook + '\nexport function query() { return ""; }')
                with self.assertRaisesRegex(ProtocolError, "teardown"):
                    self.verify(draft)

    def test_replayed_plain_dictionary_retains_json_types_on_pass(self):
        self.finding["head"]["observation"] = {"returned": {"a": [False, 0, None]}}
        self.finding["evidence_id"] = fingerprint(self.finding)
        self.choice["side"] = "head"
        (self.project / "query.mjs").write_text("""
export function query() {
  console.log('{"status":"assertion_failed"}');
  return Object.assign(Object.create(null), {a: [false, 0, null]});
}
""")
        self.assertEqual(self.verify(self.draft())["status"], "pass")

    def test_other_adapters_observations_are_not_native_drafts(self):
        for value in ({"exit": {"status": 1}}, {"raised": "ValueError"}):
            self.finding["head"]["observation"] = value
            self.finding["evidence_id"] = fingerprint(self.finding)
            with self.subTest(value=value), self.assertRaisesRegex(ProtocolError, "observation"):
                self.draft()

    def test_verification_refuses_a_test_changed_inside_the_snapshot(self):
        (self.project / "query.mjs").write_text("""
import {appendFileSync} from 'node:fs';
export function query() {
  appendFileSync('regression.test.mjs', '// changed');
  return "";
}
""")
        with self.assertRaisesRegex(ProtocolError, "draft"):
            self.verify(self.draft())
        self.assertFalse((self.project / "regression.test.mjs").exists())

    def test_existing_project_test_is_never_replaced_or_run(self):
        existing = self.project / "regression.test.mjs"
        existing.write_text("throw Error('unrelated test');")
        with self.assertRaisesRegex(ProtocolError, "already exists"):
            self.verify(self.draft())
        self.assertEqual(existing.read_text(), "throw Error('unrelated test');")

    def test_missing_dependency_reports_a_module_problem_without_project_logs(self):
        (self.project / "query.mjs").write_text("""
console.error("private");
export async function query() {
  try { await import("./missing.mjs"); } catch {}
  return "";
}
""")
        with self.assertRaisesRegex(ProtocolError, "module") as raised:
            self.verify(self.draft())
        self.assertNotIn("private", str(raised.exception))
