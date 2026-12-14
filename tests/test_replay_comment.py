import html
import importlib.util
import json
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "actions" / "replay-comment" / "publish.py"
spec = importlib.util.spec_from_file_location("replay_comment", SCRIPT)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class CommentTests(unittest.TestCase):
    def test_both_report_versions_show_distinct_json_values_in_inert_table_cells(self):
        for version in (1, 2):
            for before, after in (
                (0, "0"), (False, "false"), (None, "null"), ("a b", "a  b"),
                (" a ", 'a\tb\n"|<img> @user'), (["a  b"], ["a b"]),
            ):
                with self.subTest(version=version, before=before, after=after):
                    finding = {"target": "shop.py::stock", "type": "int", "input": 0,
                               "base": {"returned": before}, "head": {"returned": after}}
                    if version == 2:
                        finding["evidence_id"] = publisher.fingerprint(finding)
                    report = {"schema_version": version, "kind": "behavior", "status": "observed_difference",
                              "base": {"sha": "a"}, "head": {"sha": "b"}, "findings": [finding]}
                    section, = publisher.sections_for(report, "a", "b", set())
                    row = section.splitlines()[-1]
                    self.assertNotIn("<img", row)
                    self.assertNotIn("@user", row)
                    _, label, left, right, _ = row.split("|")
                    self.assertEqual(label.strip(), "Result")
                    for cell, expected in ((left, before), (right, after)):
                        visible = " ".join(html.unescape(cell).split())
                        self.assertEqual(json.loads(visible), expected)

    def test_changed_fields_preserve_quoted_keys_and_values(self):
        finding = {"target": "shop.py::stock", "type": "int", "input": 0,
                   "base": {"returned": {"a  b": False}}, "head": {"returned": {"a  b": "false"}}}
        row = html.unescape(publisher.behavior(finding).splitlines()[-1])
        self.assertEqual(row, r'| "a \u0020b" | false | "false" |')

    def test_version_two_comments_use_the_reported_ids_and_check_revisions(self):
        report = json.loads((Path(__file__).parent / "data/behavior-v2.json").read_bytes())
        base, head = report["base"]["sha"], report["head"]["sha"]
        first, later = report["findings"]
        covered = {first["evidence_id"]}
        sections = publisher.sections_for(report, base, head, covered)
        self.assertEqual(len(sections), 1)
        self.assertIn("Exception type changed", sections[0])
        self.assertIn("| Result | Raised ValueError | Raised TypeError |", sections[0])
        self.assertIn(later["evidence_id"], covered)
        with self.assertRaises(ValueError):
            publisher.sections_for(report, head, base, set())
        report["schema_version"] = 99
        with self.assertRaisesRegex(ValueError, "Unsupported behavior report version 99"):
            publisher.sections_for(report, base, head, set())

    def test_comment_rejects_malformed_v2_findings_before_rendering(self):
        report = json.loads((Path(__file__).parent / "data/behavior-v2.json").read_bytes())
        report["findings"] = [None]
        with self.assertRaisesRegex(ValueError, "Invalid behavior findings"):
            publisher.sections_for(report, report["base"]["sha"], report["head"]["sha"], set())

    def test_behavior_comment_requires_new_observed_evidence(self):
        finding = {"target": "src/checkout.py::quote", "type": "int", "input": "50",
                   "base": {"returned": False}, "head": {"raised": "ValueError"}}
        report = {"schema_version": 1, "kind": "behavior", "status": "observed_difference",
                  "base": {"sha": "a"}, "head": {"sha": "b"}, "findings": [finding, finding]}
        sections = publisher.sections_for(report, "a", "b", set())
        self.assertEqual(len(sections), 1)
        self.assertIn("New exception on PR head", sections[0])
        self.assertIn("| Result | false | Raised ValueError |", sections[0])
        self.assertEqual(publisher.sections_for(report, "a", "b", {publisher.fingerprint(finding)}), [])
        with self.assertRaises(ValueError):
            publisher.sections_for(report, "a", "c", set())
        self.assertNotIn("<img", publisher.cell("<img> | @user"))
        report["status"] = "unavailable"
        self.assertEqual(publisher.sections_for(report, "a", "b", set()), [])

    def test_selected_pytest_results_stay_in_actions(self):
        report = {"schema_version": 1, "test": "test.py::test_quote",
                  "base": {"sha": "a", "status": "passed"},
                  "head": {"sha": "b", "status": "assertion_failed"}}
        self.assertEqual(publisher.sections_for(report, "a", "b", set()), [])
        report["base"]["status"], report["head"]["status"] = "assertion_failed", "passed"
        self.assertEqual(publisher.sections_for(report, "a", "b", set()), [])
