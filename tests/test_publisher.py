"""Render typed findings and reconcile the pull request comment."""

import html
import io
import json
from pathlib import Path
import unittest
import zipfile

import test_automatic
from fixtures import GitReviewTest
from undertow import publisher
from undertow.feedback import digest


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


class PublicationFixture(GitReviewTest):
    """Publish an actual comparison against a GitHub API fixture."""
    history = test_automatic.Automatic.history
    job = test_automatic.Automatic.job
    repo = "example/store"
    engine = "e" * 40
    revision = "f" * 40

    def setUp(self):
        super().setUp()
        self.env["UNDERTOW_ENGINE"] = self.engine
        self.project = {"id": 8, "full_name": self.repo}
        self.comments = []
        self.mutations = []
        self.run = {"repository": self.project, "head_repository": self.project, "id": 101,
                    "event": "pull_request", "run_attempt": 1, "workflow_id": 11, "run_number": 5,
                    "path": publisher.CALLER, "status": "in_progress",
                    "referenced_workflows": [
                        {"path": f"alpercandemir/undertow/.github/workflows/review.yml@{self.revision}",
                         "sha": self.revision}]}

    def api(self, method, path, payload=None):
        if method != "GET":
            self.mutations.append(method)
        if method == "POST" and path.endswith("/issues/3/comments"):
            comment = dict(payload, id=900, user=publisher.BOT,
                           issue_url=f"https://api.github.com/repos/{self.repo}/issues/3")
            self.comments.append(comment)
            return comment
        self.assertEqual(method, "GET")
        return {
            "/issues/3/comments?per_page=50&page=1": self.comments,
            "/pulls/3": self.pr,
            "/actions/runs/101": self.run,
            f"/actions/workflows/11/runs?event=pull_request&head_sha={self.head}&per_page=100":
                {"total_count": 1, "workflow_runs": [self.run]},
            f"/compare/{self.target}...{self.head}?per_page=1": {"merge_base_commit": {"sha": self.base}},
            "/actions/artifacts/51": self.info,
            "/actions/artifacts/51/zip": self.data,
        }[path.removeprefix(f"/repos/{self.repo}")]

    def upload(self, data):
        self.data = data
        self.info = dict(id=51, name="undertow-review-1", expired=False, size_in_bytes=len(data),
                         digest="sha256:" + digest(data),
                         workflow_run=dict(id=101, repository_id=8, head_repository_id=8, head_sha=self.head))

    def save(self):
        self.pr = {"number": 3, "state": "open", "base": {"repo": self.project, "sha": self.target},
                   "head": {"repo": self.project, "sha": self.head}}
        self.run.update(head_sha=self.head, pull_requests=[self.pr])
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for path in self.review.rglob("*"):
                if path.is_file() and (path.name != "summary.md" or path.parent == self.review):
                    archive.write(path, path.relative_to(self.review))
        self.upload(buffer.getvalue())

    def reconcile(self, api=None, **changes):
        event = dict(repository=self.project, number=3, action="opened", pull_request=self.pr)
        inputs = dict(ENGINE=self.engine, ARTIFACT_ID="51", DIGEST="sha256:" + digest(self.data),
                      KIND="review", RESULT="success") | changes
        ctx = publisher.Context(self.repo, 101, 1, event, api or self.api)
        return publisher.publish(ctx, inputs, lambda *args: None)

    def publish(self):
        self.save()
        self.assertEqual(self.reconcile()[0], "created")
        return self.comments[0]["body"]

    def typed_change(self):
        self.history({"price.py": "def fee(x: bool): return 0"},
                     {"price.py": "def fee(x: bool): return False"})
        self.job()


class PublishedEvidence(PublicationFixture):
    def test_only_the_original_upload_is_published(self):
        self.typed_change()
        self.save()
        for obj, name, value in [
                (self.info, "expired", True), (self.info, "id", 52), (self.info, "name", "undertow-review-2"),
                (self.info, "digest", "sha256:" + "0"*64), (self.info["workflow_run"], "id", 102),
                (self.info["workflow_run"], "repository_id", 10), (self.info["workflow_run"], "head_sha", self.base)]:
            with self.subTest(field=name):
                original = obj[name]
                obj[name] = value
                self.assertEqual(self.reconcile(), ("unavailable", ""))
                obj[name] = original
        self.data += b"x"
        self.assertEqual(self.reconcile(DIGEST=self.info["digest"]), ("unavailable", ""))
        self.assertEqual(self.mutations, [])

    def test_rehashed_receipt_settings_order_and_observation_are_refused(self):
        """Even a successful upload may contain inconsistent evidence."""
        self.typed_change()
        self.save()
        with zipfile.ZipFile(io.BytesIO(self.data)) as archive:
            originals = {name: archive.read(name) for name in archive.namelist()}
        for name, edit in (
                ("none", lambda p, r, f: None),
                ("configuration", lambda p, r, f: r.update(configuration_sha256="9"*64)),
                ("repeats", lambda p, r, f: p["groups"][0].update(repeats=4)),
                ("order", lambda p, r, f: p["groups"][0]["cases"].reverse()),
                ("observation", lambda p, r, f: f["findings"][1]["head"].update(returned=0))):
            files = dict(originals)
            index, receipt, report = (json.loads(files[n]) for n in ("plan.json", "review.json", "report.json"))
            edit(index["plan"], receipt, report)
            files["report.json"] = json.dumps(report).encode()
            receipt["report_sha256"] = digest(files["report.json"])
            files["review.json"] = json.dumps(receipt).encode()
            index["receipt_sha256"][0] = digest(files["review.json"])
            index["plan_sha256"] = digest(json.dumps(index["plan"], separators=(",", ":")).encode())
            files["plan.json"] = json.dumps(index).encode()
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                for path, content in files.items():
                    archive.writestr(path, content)
            self.upload(data.getvalue())
            with self.subTest(edit=name):
                self.assertEqual(self.reconcile()[0], "created" if name == "none" else "unavailable")
                self.comments.clear()
        self.assertEqual(self.mutations, ["POST"])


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
            {"path": f"alpercandemir/undertow/.github/workflows/review.yml@{self.base}", "sha": self.base}]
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

    def test_comment_from_an_earlier_caller_with_the_adopt_workflow_can_be_cleared(self):
        from undertow.publisher import reconcile
        _, proof = reconcile(self.context, "finding")
        self.proofs.append({"name": proof, "conclusion": "success"})
        review, = self.job["referenced_workflows"]
        adopt = dict(review, path=review["path"].replace("review.yml", "adopt.yml"))
        other = dict(review, path=review["path"].replace("review.yml", "other.yml"))
        for refs in ([], [adopt], [review, review], [review, other], [review, dict(adopt, sha=self.head)]):
            self.source = dict(self.job, referenced_workflows=refs)
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                reconcile(self.context, "")
        self.assertEqual(self.writes, ["POST"])
        self.source = dict(self.job, referenced_workflows=[review, adopt])
        reconcile(self.context, "")
        self.assertEqual(self.writes, ["POST", "DELETE"])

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
