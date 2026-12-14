"""Native checkout evidence against two disposable commits."""

import json
from pathlib import Path
import subprocess
import sys

from fixtures import GitReviewTest
from native_runtime import requires_node, requires_typescript

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "actions/behavior-replay/javascript.py"
EXAMPLES = ROOT / "examples/javascript-replay"


@requires_node
class NativeReview(GitReviewTest):
    def review(self, *args, expected=0):
        run = subprocess.run([sys.executable, "-IB", CLI, "--repo", self.worktree,
                              "--against", "HEAD^", "--output", self.output, *args],
                             cwd=self.directory, env=self.env, text=True, capture_output=True, timeout=60)
        self.assertEqual(run.returncode, expected, run.stderr + run.stdout)
        return run

    def test_only_empty_options_clear_the_query(self):
        project = EXAMPLES / "javascript"
        source = (project / "query.mjs").read_text()
        self.comparison({"query.mjs": source, "undertow.yml": (project / "undertow.yml").read_text()},
                        {"query.mjs": source.replace('?? "?page=2"', '?? ""')})
        (self.worktree / "query.mjs").write_text("process.exit(99)")
        run = self.review()
        report = self.read_report()
        self.assertEqual(report["status"], "observed_difference")
        self.assertEqual([item["case"]["id"] for item in report["cases"]], ["omitted", "empty", "rejected"])
        self.assertEqual([item["disposition"] for item in report["cases"]],
                         ["unchanged", "confirmed_difference", "unchanged"])
        self.assertEqual(report["coverage"]["comparable"], 3)
        finding, = report["findings"]
        self.assertEqual(finding["case"], {"id": "empty", "input": [{}]})
        self.assertEqual(finding["base"], {"revision": self.base, "observation": {"returned": "?page=2"}})
        self.assertEqual(finding["head"], {"revision": self.head, "observation": {"returned": ""}})
        self.assertEqual(report["cases"][1]["evidence_id"], finding["evidence_id"])
        self.assertNotIn("Native test export is unsupported", run.stdout)
        self.assertEqual(run.stdout, (self.output / "summary.md").read_text())
        self.assertEqual(sorted(p.name for p in self.output.iterdir()), ["report.json", "summary.md"])

    @requires_typescript
    def test_typescript_rebuilds_the_selected_sources(self):
        files = {p.name: p.read_text() for p in (EXAMPLES / "typescript").iterdir() if p.is_file()}
        stale = 'export function fallback() { return "stale"; }'
        files.update({"dist/query.js": "throw Error()", "options.js": stale, "query.js": "throw Error()"})
        self.comparison(files, {"options.ts": files["options.ts"].replace('"?page=2"', '""')})
        (self.worktree / "options.ts").unlink()
        self.review()
        report = self.read_report()
        self.assertEqual(report["coverage"]["counts"], {"unchanged": 2, "confirmed_difference": 1})
        finding, = report["findings"]
        self.assertEqual(finding["case"], {"id": "empty", "input": [{}]})
        self.assertEqual(finding["base"], {"revision": self.base, "observation": {"returned": "?page=2"}})
        self.assertEqual(finding["head"], {"revision": self.head, "observation": {"returned": ""}})
        self.assertEqual((self.worktree / "options.js").read_text(), stale)

    @requires_typescript
    def test_discover_edit_and_run_without_loading_during_suggestion(self):
        import yaml

        marker = self.directory / "loaded"
        before = f'import fs from "node:fs"; fs.writeFileSync({json.dumps(str(marker))}, "x");\n'
        before += (EXAMPLES / "javascript/query.mjs").read_text()
        before += "export function unchanged() { return 1; }"
        self.comparison({"api.mjs": before, "ignored.js": "exports.x = 1"},
                        {"api.mjs": before.replace('?? "?page=2"', '?? ""'), "ignored.js": "exports.x = 2"})
        self.review("--discover")
        self.assertFalse(marker.exists())
        discovery = json.loads((self.output / "discovery.json").read_bytes())
        self.assertEqual((discovery["base"], discovery["head"]), (self.base, self.head))
        self.assertIn("ignored.js", str(discovery["notes"]))
        self.assertFalse((self.output / "report.json").exists())
        suggestion, = self.output.glob("*.yml")
        config = yaml.safe_load(suggestion.read_text())
        self.assertEqual(config["javascript"], {"module": "./api.mjs", "export": "query"})
        self.assertEqual(config["cases"], {"count": [0], "enabled": [False]})
        config["cases"] = {"omit": [], "edited": [{}]}
        suggestion.write_text(json.dumps(config))
        self.output = self.directory / "edited"
        self.review("--config", suggestion)
        finding, = self.read_report()["findings"]
        self.assertEqual(finding["case"], {"id": "edited", "input": [{}]})

    @requires_typescript
    def test_class_change_is_neither_a_suggestion_nor_a_clean_comparison(self):
        self.comparison({"api.mjs": "export class Query { field = 1; }"},
                        {"api.mjs": "export class Query { field = 2; }"})
        run = self.review("--discover", expected=1)
        self.assertIn("unsupported", run.stdout)
        self.assertIn("Query", run.stdout)
        self.assertFalse(list(self.output.glob("*.yml")))
        self.output = self.directory / "explicit"
        (self.worktree / "undertow.yml").write_text(json.dumps({
            "version": 1, "name": "query", "javascript": {"module": "./api.mjs", "export": "Query"},
            "cases": {"one": []}}))
        self.review(expected=1)
        report = self.read_report()
        self.assertEqual(report["status"], "unavailable")
        self.assertIn("class", report["cases"][0]["reason"])
        self.assertEqual(report["coverage"]["comparable"], 0)

    def test_unsupported_and_timed_out_cases_do_not_hide_a_throw_to_rejection(self):
        source = (EXAMPLES / "runtime.mjs").read_text()
        config = {"version": 1, "name": "mixed", "javascript": {"module": "./runtime.mjs", "export": "run"},
                  "timeout_ms": 500, "cases": {"bad": ["undefined"], "pending": ["pending"],
                                               "error": ["throw"], "ok": [False]}}
        self.comparison({"runtime.mjs": source, "undertow.yml": json.dumps(config)},
                        {"runtime.mjs": source.replace("throw new TypeError()", "return Promise.reject(new TypeError())")})
        self.review()
        report = self.read_report()
        self.assertEqual(report["status"], "observed_difference")
        self.assertEqual(report["coverage"]["counts"], {"unsupported": 1, "unavailable": 1,
                                                       "confirmed_difference": 1, "unchanged": 1})
        self.assertEqual(report["coverage"]["attempted"], 3)
        self.assertEqual(report["coverage"]["comparable"], 2)
        finding, = report["findings"]
        self.assertEqual(finding["base"]["observation"], {"raised": "throw:TypeError"})
        self.assertEqual(finding["head"]["observation"], {"raised": "reject:TypeError"})

    @requires_typescript
    def test_broken_typescript_on_head_cannot_reuse_javascript(self):
        config = {"version": 1, "name": "value", "javascript": {"module": "./a.ts", "export": "value"},
                  "cases": {"one": []}}
        self.comparison({"a.ts": "export function value(): number { return 1; }",
                         "a.js": "export function value() { return 1; }", "undertow.yml": json.dumps(config)},
                        {"a.ts": "export function value( {"})
        self.review(expected=1)
        report = self.read_report()
        self.assertEqual(report["status"], "unavailable")
        self.assertIsNone(report["coverage"]["percentage"])
        self.assertIn("head: TypeScript build failed", report["cases"][0]["reason"])

    @requires_typescript
    def test_mixed_exports_explain_each_unsupported_change(self):
        source = """export const first = 1;
export const second = () => 2;
export function pair(x, y) { return x + y; }
export function label() { return "before"; }
"""
        candidate = source.replace("1", "3").replace("2", "4").replace("x + y", "x - y").replace("before", "after")
        self.comparison({"mixed.mjs": source}, {"mixed.mjs": candidate})
        self.review("--discover")
        discovery = json.loads((self.output / "discovery.json").read_bytes())
        self.assertEqual(discovery["suggestions"], ["01-label.yml"])
        notes = "\n".join(discovery["notes"])
        for name in ("first", "second", "pair"):
            self.assertIn(name, notes)
        self.assertIn("parameter", next(line for line in discovery["notes"] if "pair" in line))
