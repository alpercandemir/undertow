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


class FeedbackTests(unittest.TestCase):
    def test_fee_finding_is_typed_and_a_complete_match_stays_quiet(self):
        from undertow.feedback import render
        report = json.loads((Path(__file__).parent / "data/payment/session14.json").read_bytes())
        body = html.unescape(render([report]))
        for part in ("100", "number 0", "number 5", "6 comparable", "intentional"):
            self.assertIn(part, body)
        report.update(status="no_observed_difference", findings=[])
        self.assertEqual(render([report]), "")

    def test_partial_coverage_and_unknown_legacy_counts(self):
        from undertow.feedback import render
        report = json.loads((Path(__file__).parent / "data/payment/session14.json").read_bytes())
        for case, disposition in zip(report["cases"], ["unsupported", "not_evaluated", "unconfirmed"]):
            case["disposition"] = disposition
            case["reason"] = "PRIVATE"
        body = render([report])
        for part in ("Partial", "1 unsupported", "1 skipped", "1 unconfirmed", "5 attempted", "3 comparable"):
            self.assertIn(part, body)
        self.assertNotIn("PRIVATE", body)
        report.pop("cases")
        report["schema_version"] = 1
        self.assertIn("unknown", render([report]))

    def test_ordered_native_arguments_and_inert_distinct_calls(self):
        from undertow.feedback import render
        cases = [[], [{}], [{"nested": {"z": False, "a": 0}}], [{"nested": {"a": 0, "z": False}}]]
        report = {"kind": "javascript", "status": "observed_difference", "schema_version": 1,
                  "cases": [{"disposition": "confirmed_difference"}] * len(cases),
                  "findings": [{"case": {"id": "same", "input": value},
                                "base": {"observation": {"returned": 0}},
                                "head": {"observation": {"returned": False}}} for value in cases]}
        report["scenario"] = {"id": "@here|<img>\n\u202e"}
        body = render([report])
        for unsafe in ("@", "<img>", "\u202e"):
            self.assertNotIn(unsafe, body)
        for value in cases:
            self.assertIn(json.dumps(value), html.unescape(body))
        self.assertEqual(body.count("boolean false"), 4)

    def test_command_and_http_project_only_public_fields(self):
        from undertow.feedback import render
        for kind, before, after, expected in [
            ("command", {"exit": {"status": 1, "stderr": "PRIVATE"}}, {"exit": {"status": 0}}, "exit 1"),
            ("http", {"returned": [{"status": 201, "body": "PRIVATE"}]},
             {"returned": [{"status": 200}]}, "201"),
        ]:
            report = {"kind": kind, "status": "observed_difference", "scenario": {"id": "task"},
                      "cases": [{"disposition": "confirmed_difference"}],
                      "findings": [{"case": {"id": "one", "input": "PRIVATE", "input_sha256": "a"*64},
                                    "base": {"observation": before}, "head": {"observation": after}}]}
            body = render([report])
            self.assertIn(expected, body)
            self.assertNotIn("PRIVATE", body)


class PublisherAPI(unittest.TestCase):
    def setUp(self):
        from undertow.publisher import Context
        self.repo = "example/project"
        self.target, self.head, self.base = "a"*40, "b"*40, "c"*40
        self.project = {"full_name": self.repo, "id": 8}
        self.pr = {"number": 3, "state": "open", "base": {"sha": self.target, "repo": self.project},
                   "head": {"sha": self.head, "repo": self.project}}
        self.event = {"action": "opened", "number": 3, "repository": self.project, "pull_request": self.pr}
        self.job = {"id": 101, "run_attempt": 1, "head_sha": self.head, "event": "pull_request",
                    "repository": self.project, "head_repository": self.project, "workflow_id": 11,
                    "path": ".github/workflows/undertow.yml", "run_number": 12, "status": "in_progress",
                    "pull_requests": [{"number": 3}]}
        self.job["referenced_workflows"] = [
            {"path": f"alpercandemir/undertow/.github/workflows/{name}.yml@{self.base}", "sha": self.base}
            for name in ("review", "adopt")]
        self.source = self.job
        self.comments, self.proofs, self.writes = [], [], []
        self.newer = []
        self.context = Context(self.repo, 101, 1, self.event, self.api)

    def api(self, method, path, payload=None):
        if method == "GET":
            if "/issues/3/comments?" in path:
                return self.comments
            if path.endswith("/pulls/3"):
                return self.pr
            if path.endswith("/actions/runs/101"):
                return self.job
            if "/workflows/11/runs?" in path:
                return {"total_count": 1 + len(self.newer), "workflow_runs": self.newer + [self.job]}
            if path.endswith("/attempts/1"):
                return self.source
            if "/attempts/1/jobs?" in path:
                return {"total_count": 1, "jobs": [{"name": "review / publish", "run_id": 101, "run_attempt": 1, "steps": self.proofs}]}
            self.fail(path)
        self.writes.append(method)
        if method == "POST":
            self.comments.append({"id": 900, "issue_url": f"https://api.github.com/repos/{self.repo}/issues/3",
                                  "user": {"login": "github-actions[bot]", "id": 41898282, "type": "Bot"}})
        comment = next(c for c in self.comments if c["id"] == 900)
        if method == "DELETE":
            self.comments.remove(comment)
            return
        comment.update(payload)
        return comment

    def test_retry_copied_markers_and_fix(self):
        from undertow.publisher import reconcile
        status, proof = reconcile(self.context, "finding")
        self.assertEqual(self.writes, ["POST"])
        self.proofs.append({"name": proof, "conclusion": "success"})
        self.comments.insert(0, dict(self.comments[0], id=901, user={"login": "user"}))
        self.comments.insert(0, dict(self.comments[1], id=902))
        self.assertEqual(reconcile(self.context, "finding")[0], "current")
        _, proof = reconcile(self.context, "updated")
        self.proofs.append({"name": proof, "conclusion": "success"})
        reconcile(self.context, "")
        self.assertEqual(self.writes, ["POST", "PATCH", "DELETE"])
        self.assertEqual([c["id"] for c in self.comments], [902, 901])

    def test_stale_head_closed_fork_attempt_and_later_same_head_run(self):
        from undertow.publisher import reconcile
        for obj, key, value in [(self.pr, "state", "closed"), (self.pr["head"], "sha", self.base),
                                (self.pr["head"], "repo", {"full_name": "fork/example"}),
                                (self.job, "run_attempt", 2)]:
            old = obj[key]
            obj[key] = value
            with self.assertRaises(ValueError):
                reconcile(self.context, "finding")
            obj[key] = old
        self.newer.append(dict(self.job, run_number=13, id=102))
        with self.assertRaises(ValueError):
            reconcile(self.context, "finding")
        self.assertEqual(self.writes, [])

    def test_missing_grant_never_retries_or_replaces_result(self):
        from undertow.publisher import publish
        def denied(*args):
            raise PermissionError("PRIVATE")
        self.context.api = denied
        self.assertEqual(publish(self.context, {}, denied), ("unavailable", ""))
        self.assertEqual(self.writes, [])

    def test_replaced_artifact_or_wrong_attempt_is_refused(self):
        from undertow.publisher import artifact
        origin = {"id": 101, "repository_id": 8, "head_repository_id": 8, "head_sha": self.head}
        item = {"id": 51, "workflow_run": origin, "digest": "sha256:" + "f"*64,
                "expired": False, "size_in_bytes": 30, "name": "undertow-review-1"}
        self.context.api = lambda *args: item
        for key, value in [("id", 52), ("name", "undertow-review-2"), ("expired", True),
                           ("size_in_bytes", 999999999), ("workflow_run", dict(origin, id=99))]:
            old = item[key]
            item[key] = value
            with self.assertRaises(ValueError):
                artifact(self.context, 51, "review", "f"*64)
            item[key] = old

    def test_api_posts_json_to_the_fixed_repository_endpoint(self):
        from unittest.mock import patch
        from undertow.publisher import github
        with patch.dict("os.environ", GH_TOKEN="fixture"), patch("undertow.publisher.read", return_value=b'{"id":1}') as send:
            self.assertEqual(github("POST", "/repos/example/project/issues/3/comments", {"body": "text"}), {"id": 1})
        request, = send.call_args.args
        self.assertEqual(request.full_url, "https://api.github.com/repos/example/project/issues/3/comments")
        self.assertEqual(json.loads(request.data), {"body": "text"})

    def test_a_valid_looking_step_from_an_unrelated_workflow_is_not_ownership(self):
        from undertow.publisher import reconcile
        _, proof = reconcile(self.context, "finding")
        self.proofs.append({"name": proof, "conclusion": "success"})
        self.source = dict(self.job, path=".github/workflows/other.yml")
        with self.assertRaises(ValueError):
            reconcile(self.context, "")
        self.assertEqual(self.writes, ["POST"])

    def test_permission_denial_happens_after_evidence_validation_and_is_not_retried(self):
        from undertow.publisher import publish
        def denied(method, path, payload=None):
            if "/compare/" in path:
                return {"merge_base_commit": {"sha": self.base}}
            if method == "POST":
                self.writes.append(method)
                raise PermissionError("PRIVATE")
            return self.api(method, path, payload)
        self.context.api = denied
        inputs = dict(ENGINE=self.base, KIND="invalid", RESULT="failure", ARTIFACT_ID="", DIGEST="")
        self.assertEqual(publish(self.context, inputs, lambda *args: None), ("unavailable", ""))
        self.assertEqual(self.writes, ["POST"])

    def test_stale_delivery_after_validation_cannot_clear_newer_feedback(self):
        from undertow.publisher import publish, reconcile
        _, proof = reconcile(self.context, "finding")
        self.proofs.append({"name": proof, "conclusion": "success"})
        def race(method, path, payload=None):
            if "/compare/" in path:
                self.job["run_attempt"] += 1
                return {"merge_base_commit": {"sha": self.base}}
            return self.api(method, path, payload)
        self.context.api = race
        inputs = dict(ENGINE=self.base, KIND="invalid", RESULT="failure", ARTIFACT_ID="", DIGEST="")
        self.assertEqual(publish(self.context, inputs, lambda *args: None), ("unavailable", ""))
        self.assertEqual(self.writes, ["POST"])

    def test_same_head_from_different_pr_or_unpinned_workflow_is_refused(self):
        from undertow.publisher import reconcile
        for key, value in [("pull_requests", [{"number": 9}]), ("referenced_workflows", []),
                           ("event", "push"), ("run_attempt", True)]:
            old = self.job[key]
            self.job[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                reconcile(self.context, "finding")
            self.job[key] = old
        self.assertEqual(self.writes, [])


class UnsafeArchive(unittest.TestCase):
    def test_out_of_bounds_compressed_data_and_ambiguous_json_are_rejected(self):
        import io
        import zipfile
        from undertow.publication import decode, read_archive
        for data in (b'{"version":1,"version":2}', b'{"number":1e400}', b'{"number":NaN}'):
            with self.assertRaises(ValueError):
                decode(data)
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
            output.writestr("summary.md", b"a" * 5000000)
        with self.assertRaises(ValueError):
            read_archive(archive.getvalue())

    def test_markup_and_control_characters_do_not_escape_or_flood_the_comment(self):
        from undertow.feedback import render
        report = json.loads((Path(__file__).parent / "data/payment/session14.json").read_bytes())
        finding, = report["findings"]
        finding["case"] = "@org/team\n<details>\x00\u202e|[link](https://example.com)"
        finding["head"] = {"returned": "PRIVATE" * 3000}
        report["findings"] *= 240
        body = render([report])
        self.assertLess(len(body.encode()), 60000)
        self.assertIn("Showing", body)
        for token in ("@", "<details>", "\x00", "\u202e", "https:", "PRIVATE"):
            self.assertNotIn(token, body)
