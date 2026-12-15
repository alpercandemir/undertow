"""Copy from an actual publisher body and dispatch against a GitHub API fixture."""

import base64
import copy
import hashlib
import io
import json
import re
import zipfile

import test_automatic
from fixtures import GitReviewTest
from undertow import publisher
from undertow.feedback import digest


class DecisionFixture(GitReviewTest):
    history = test_automatic.Automatic.history
    job = test_automatic.Automatic.job
    repo = "example/store"
    review_id = 101
    dispatch_id = 202
    engine = "e" * 40
    revision = "f" * 40

    def setUp(self):
        super().setUp()
        self.env["UNDERTOW_ENGINE"] = self.engine
        self.project = {"id": 8, "full_name": self.repo, "default_branch": "main"}
        self.comments = []
        self.mutations = []
        self.actor = {"login": "reviewer", "id": 42}
        self.grant = {"permission": "write", "user": self.actor}
        self.run = {"repository": self.project, "head_repository": self.project, "id": 101,
                    "event": "pull_request", "run_attempt": 1, "workflow_id": 11, "run_number": 5,
                    "path": publisher.CALLER, "status": "in_progress", "head_branch": "fee",
                    "referenced_workflows": [
                        {"path": f"alpercandemir/undertow/.github/workflows/{name}.yml@{self.revision}",
                         "sha": self.revision} for name in ("review", "adopt")]}

    def api(self, method, path, payload=None):
        if method != "GET":
            self.mutations.append(method)
        if method == "POST" and path.endswith("/issues/3/comments"):
            comment = dict(payload, id=900, user=publisher.BOT,
                           issue_url=f"https://api.github.com/repos/{self.repo}/issues/3")
            self.comments.append(comment)
            return comment
        self.assertEqual(method, "GET")
        root = f"/repos/{self.repo}"
        self.assertTrue(path.startswith(root))
        route = path[len(root):]
        return {
            f"/actions/runs/{self.dispatch_id}": self.manual,
            f"/actions/runs/{self.review_id}/attempts/1": self.attempt,
            f"/actions/runs/{self.review_id}/attempts/1/jobs?per_page=100": self.jobs,
            f"/contents/{publisher.CALLER}?ref={self.run['head_sha']}": self.caller,
            f"/contents/{publisher.CALLER}?ref={self.target}": self.default_caller,
            "": self.project,
            "/git/ref/heads/main": {"ref": "refs/heads/main", "object": {"sha": self.target}},
            "/collaborators/reviewer/permission": self.grant,
            "/issues/3/comments?per_page=50&page=1": self.comments,
            "/pulls/3": self.pr,
            f"/actions/runs/{self.review_id}": self.run,
            f"/actions/workflows/11/runs?event=pull_request&head_sha={self.run['head_sha']}&per_page=100":
                {"total_count": 1 + len(self.newer), "workflow_runs": [self.run, *self.newer]},
            f"/compare/{self.target}...{self.head}?per_page=1": {"merge_base_commit": {"sha": self.base}},
            "/actions/artifacts/51": self.info,
            "/actions/artifacts/51/zip": self.data,
        }[route]

    def publish(self):
        self.pr = {"number": 3, "state": "open",
                   "base": {"repo": self.project, "ref": "main", "sha": self.target},
                   "head": {"repo": self.project, "ref": "fee", "sha": self.head}}
        self.run.update(id=self.review_id, head_sha=self.head, pull_requests=[self.pr])
        event = dict(repository=self.project, number=3, action="opened", pull_request=self.pr)
        ctx = publisher.Context(self.repo, self.review_id, 1, event, self.api)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for path in self.review.rglob("*"):
                if path.is_file() and (path.name != "summary.md" or path.parent == self.review):
                    archive.write(path, path.relative_to(self.review))
        self.data = buffer.getvalue()
        self.info = dict(id=51, name="undertow-review-1", expired=False, size_in_bytes=len(self.data),
                         digest="sha256:" + digest(self.data),
                         workflow_run=dict(id=self.review_id, repository_id=8, head_repository_id=8, head_sha=self.head))
        self.newer = []
        caller = (test_automatic.ROOT / "docs/examples/undertow-pr.yml").read_text()
        data = re.sub(r"(?m)@\w{40}$", "@" + self.revision, caller).encode()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        self.default_caller = dict(type="file", sha=blob, encoding="base64", content=base64.b64encode(data).decode())
        self.caller = self.default_caller.copy()
        self.manual = dict(self.run, id=self.dispatch_id, event="workflow_dispatch", head_sha=self.target,
                           head_branch="main", actor=self.actor, triggering_actor=self.actor, pull_requests=[])
        self.jobs = {"total_count": 1, "jobs": [
            dict(name="review / review", run_attempt=1, run_id=self.review_id, head_sha=self.head,
                 conclusion="success", steps=[dict(name="Save the comparison and receipt", conclusion="success"),
                 dict(name="undertow-review-1-51-" + digest(self.data), conclusion="success")])]}
        self.attempt = {}
        inputs = dict(ENGINE=self.engine, ARTIFACT_ID="51", DIGEST=self.info["digest"], KIND="review", RESULT="success")
        status, _ = publisher.publish(ctx, inputs, lambda *args: None)
        self.assertEqual(status, "created")
        self.run.update(status="completed", conclusion="success")
        self.attempt = copy.deepcopy(self.run)
        return self.comments[0]["body"]

    def two_findings(self):
        self.history({"price.py": "def fee(x: bool): return 0"},
                     {"price.py": "def fee(x: bool): return False"})
        self.job()
        body = self.publish()
        references = re.findall(r"`(ut1\.[^\x60]+)`", body)
        self.assertEqual(len(references), 2)
        self.assertIn("Copy one reference", body)
        self.assertIn("may fail on this PR", body)
        self.assertIn(f"https://github.com/{self.repo}/actions/workflows/undertow.yml", body)
        self.assertNotEqual(*references)
        return references[1]

    def inputs(self, reference, choice, **changes):
        env = dict(GITHUB_REPOSITORY=self.repo, GITHUB_REPOSITORY_ID="8", GITHUB_RUN_ID=str(self.dispatch_id),
                   GITHUB_RUN_ATTEMPT="1", GITHUB_ACTOR="reviewer", GITHUB_ACTOR_ID="42",
                   GITHUB_TRIGGERING_ACTOR="reviewer", GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_REF="refs/heads/main", GITHUB_SHA=self.target, ENGINE=self.engine,
                   FINDING=reference, CHOICE=choice)
        env.update(changes)

        def fetch(url):
            prefix = f"https://raw.githubusercontent.com/alpercandemir/undertow/{self.revision}/"
            self.assertTrue(url.startswith(prefix))
            template = (test_automatic.ROOT / url.removeprefix(prefix)).read_text()
            return re.sub(r"[a-f0-9]{40}", lambda m: self.engine if "ENGINE: " + m[0] in template else m[0],
                          template).encode()

        return env, fetch

    def dispatch(self, reference, choice, expected=0, **changes):
        from undertow.decision import decide
        env, fetch = self.inputs(reference, choice, **changes)
        code, summary, selected = decide(env, self.api, fetch)
        if code or choice == "skip":
            self.assertIsNone(selected)
        self.assertEqual(code, expected, summary)
        self.assertEqual(self.mutations, ["POST"])  # Only the advisory publisher.
        self.assertEqual(len(self.comments), 1)
        return summary


class Decision(DecisionFixture):
    def test_second_reference_cannot_follow_recurring_python_id_to_new_head(self):
        reference = self.two_findings()
        before = json.loads((self.review / "report.json").read_bytes())["findings"][1]
        self.git("switch", "--detach", "-q", self.head)
        self.head = self.commit({"note2": "push"}, "advance head")
        self.git("switch", "--detach", "-q", self.target)
        self.job(name="moved")
        after = json.loads((self.review / "report.json").read_bytes())["findings"][1]
        self.assertEqual(before, after)
        self.assertNotEqual(self.run["head_sha"], self.head)
        self.pr["head"]["sha"] = self.head
        rejection = self.dispatch(reference, "base", expected=1)
        self.assertIn("PR head", rejection)
        self.assertIn("/actions/workflows/undertow.yml", rejection)

    def test_fresh_choice_binds_the_read_only_request(self):
        from undertow.decision import decide
        reference = self.two_findings()
        self.assertIn("commit one test", self.comments[0]["body"])
        for choice in ("base", "head", "skip", ""):
            env, fetch = self.inputs(reference, choice)
            code, body, selection = decide(env, self.api, fetch)
            self.assertEqual(code, int(not choice), body)
            if choice in ("base", "head"):
                self.assertEqual(selection.binding["reference"], reference)
                self.assertEqual(selection.binding["choice"], choice)
                self.assertEqual(selection.binding["head"], self.head)
                self.assertEqual(selection.binding["dispatch"], 202)
                self.assertEqual(selection.archive, self.data)
            else:
                self.assertIsNone(selection)
        self.pr["head"]["ref"] = "main"
        self.run["head_branch"] = self.attempt["head_branch"] = "main"
        self.dispatch(reference, "base", 1)

    def test_current_second_finding_both_choices_are_read_only(self):
        import html
        reference = self.two_findings()
        for side, result in (("base", "number 0"), ("head", "boolean false")):
            body = html.unescape(self.dispatch(reference, side))
            for value in ("Selected expectation", "reviewer", "fee", "auto_2", self.base, self.head, self.target,
                          f"**{side}**", result, reference.split(".")[-1], "/runs/101/attempts/1",
                          "guarded commit", "this dispatch"):
                self.assertIn(value, body)
            self.assertRegex(body, r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
            self.assertLess(len(body.encode()), 8192)

    def test_skip_empty_and_malformed_decisions(self):
        reference = self.two_findings()
        self.assertIn("Skipped", self.dispatch(reference, "skip"))
        self.assertIn("Skipped", self.dispatch("", "skip"))
        for side in ("", "BASE", "head\n", "other"):
            self.assertIn("choice", self.dispatch(reference, side, 1))
        for key in ("", reference[:-1], reference + "\n", "PRIVATE" * 5000, reference + reference):
            self.assertNotIn("PRIVATE", self.dispatch(key, "base", 1))

    def test_changed_live_target_even_if_pull_metadata_lags(self):
        reference = self.two_findings()
        self.pr["base"]["ref"] = "release"
        original = self.api

        def moved(method, path, payload=None):
            if path.endswith("/git/ref/heads/release"):
                return {"ref": "refs/heads/release", "object": {"sha": self.head}}
            return original(method, path, payload)
        self.api = moved
        self.dispatch(reference, "base", 1)

    def test_same_untrusted_caller_on_both_tips_cannot_change_the_form(self):
        key = self.two_findings()
        for caller in (self.caller, self.default_caller):
            caller.update(sha="d"*40, content="ZmFrZQ==")
        self.dispatch(key, "head", 1)

    def test_fresh_default_branch_writer_only(self):
        reference = self.two_findings()
        for key, bad in [("GITHUB_REF", "refs/heads/other"), ("GITHUB_REF", "refs/tags/main"),
                         ("GITHUB_RUN_ATTEMPT", "2"), ("GITHUB_EVENT_NAME", "pull_request"),
                         ("GITHUB_TRIGGERING_ACTOR", "other"), ("GITHUB_ACTOR_ID", "55"),
                         ("GITHUB_SHA", self.base), ("GITHUB_REPOSITORY_ID", "9")]:
            with self.subTest(key=key):
                self.dispatch(reference, "head", 1, **{key: bad})
        self.grant["permission"] = "read"
        self.assertIn("authority", self.dispatch(reference, "head", 1))

    def test_only_the_trusted_attempt_and_original_upload(self):
        key = self.two_findings()
        job = self.jobs["jobs"][0]
        for obj, name, value in [
                (self.manual, "path", "other"), (self.manual, "id", 99),
                (self.manual, "referenced_workflows", []), (self.manual, "event", "push"),
                (self.caller, "sha", "0"*40), (self.run, "run_attempt", 2),
                (self.run, "pull_requests", [self.pr, self.pr]), (self.run, "event", "push"),
                (self.run, "head_branch", "other"), (self.run, "conclusion", "failure"),
                (self.attempt, "id", 999), (self.attempt, "run_attempt", 2),
                (self.attempt, "referenced_workflows", []), (self.attempt, "workflow_id", 55),
                (self.jobs, "total_count", 2), (job, "run_attempt", 2), (job, "name", "other"),
                (job["steps"][0], "conclusion", "failure"), (job["steps"][1], "name", "substitution"),
                (self.info, "expired", True), (self.info, "id", 52), (self.info, "name", "undertow-review-2"),
                (self.info["workflow_run"], "repository_id", 10), (self.info, "digest", "sha256:" + "0"*64),
                (self.pr, "state", "closed"), (self.pr["head"], "repo", dict(self.project, id=10)),
                (self.pr["base"], "sha", self.base)]:
            with self.subTest(field=name, value=str(value)[:10]):
                original = obj[name]
                try:
                    obj[name] = value
                    self.dispatch(key, "head", 1)
                finally:
                    obj[name] = original
        self.newer.append(dict(self.run, id=103, run_number=7))
        self.dispatch(key, "head", 1)

    def replace_archive(self, reference, edit):
        """Even a successful upload may contain inconsistent evidence."""
        with zipfile.ZipFile(io.BytesIO(self.data)) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        index = json.loads(files["plan.json"])
        receipt = json.loads(files["review.json"])
        report = json.loads(files["report.json"])
        edit(index["plan"], receipt, report)
        files["report.json"] = json.dumps(report).encode()
        receipt["report_sha256"] = digest(files["report.json"])
        files["review.json"] = json.dumps(receipt).encode()
        index["receipt_sha256"][0] = digest(files["review.json"])
        index["plan_sha256"] = digest(json.dumps(index["plan"], separators=(",", ":")).encode())
        files["plan.json"] = json.dumps(index).encode()
        return self.upload_files(files, reference)

    def upload_files(self, files, reference):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        self.data = data.getvalue()
        checksum = digest(self.data)
        self.info.update(digest="sha256:" + checksum, size_in_bytes=len(self.data))
        self.jobs["jobs"][0]["steps"][1]["name"] = "undertow-review-1-51-" + checksum
        return reference.replace(reference.split(".")[5], checksum)

    def test_rehashed_receipt_settings_order_and_observation(self):
        reference = self.two_findings()
        original = self.data
        for edit in (
                lambda p, r, f: r.update(configuration_sha256="9"*64),
                lambda p, r, f: p["groups"][0].update(repeats=4),
                lambda p, r, f: p["groups"][0]["cases"].reverse(),
                lambda p, r, f: f["findings"][1]["head"].update(returned=0)):
            self.data = original
            with self.subTest(line=edit.__code__.co_firstlineno):
                key = self.replace_archive(reference, edit)
                self.assertIn("receipts", self.dispatch(key, "head", 1))

    def test_command_finding_is_report_only_even_with_a_constructed_key(self):
        self.history({"stock.py": "print(1)"}, {"stock.py": "print(2)"},
                     {"undertow.yml": "version: 1\nname: stock\ncommand: [python3, ./stock.py]\ncases: {x: 0}"})
        result = self.job()
        self.assertNotIn("ut1.", self.publish())
        key, = result["results"][0]["findings"]
        reference = f"ut1.3.101.1.51.{digest(self.data)}.{key}"
        self.assertIn("supported finding", self.dispatch(reference, "head", 1))

    def test_missing_and_changed_evidence_and_late_races(self):
        reference = self.two_findings()
        self.dispatch(reference[:-64] + "0"*64, "base", 1)
        self.dispatch(reference.replace(".51.", ".55."), "base", 1)
        self.dispatch(reference.replace(".101.", ".103."), "base", 1)
        original = self.api
        for obj, field, value in ((self.pr["head"], "sha", self.base), (self.grant, "permission", "none"),
                                  (self.run, "run_attempt", 2), (self.pr, "state", "closed")):
            old = obj[field]

            def race(method, path, payload=None):
                data = original(method, path, payload)
                if path.endswith("/zip"):
                    obj[field] = value
                return data
            self.api = race
            self.dispatch(reference, "head", 1)
            obj[field] = old
        self.api = original

        def denied(method, path, payload=None):
            raise PermissionError("PRIVATE")
        self.api = denied
        self.assertNotIn("PRIVATE", self.dispatch(reference, "head", 1))
        self.api = original
        self.data += b"x"
        self.dispatch(reference, "base", 1)

    @test_automatic.requires_node
    @test_automatic.requires_typescript
    def test_ordered_native_case_from_an_additional_scenario(self):
        source = "export function query(o) { return o?.value ?? 0 }"
        self.history({"api.mjs": source, "run.py": "print(1)"},
                     {"api.mjs": source.replace("?? 0", "?? false")},
                     {"undertow.yml": "version: 1\nname: task\ncommand: [python3, ./run.py]\ncases: {one: 0}"})
        result = self.job()
        key = result["results"][1]["findings"][1]
        reference = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())[1]
        body = self.dispatch(reference, "head")
        for value in (key, "boolean false", "number 0", result["receipt_sha256"][1]):
            self.assertIn(value, body)

    def test_http_finding_is_report_only(self):
        example = test_automatic.ROOT / "examples/http-replay"
        source = (example / "orders.py").read_text()
        self.history({"orders.py": source}, {"orders.py": source.replace("201", "202")},
                     {"undertow.yml": (example / "undertow.yml").read_text()})
        result = self.job()
        key, = result["results"][0]["findings"]
        self.assertNotIn("ut1.", self.publish())
        self.assertIn("supported finding", self.dispatch(f"ut1.3.101.1.51.{digest(self.data)}.{key}", "base", 1))

    def test_refuse_changed_source_templates_or_unrelated_revision(self):
        key = self.two_findings()
        self.manual["referenced_workflows"] = [
            {"path": f"alpercandemir/undertow/.github/workflows/{name}.yml@{'c'*40}", "sha": "c"*40}
            for name in ("review", "adopt")]
        self.dispatch(key, "base", 1)
        self.manual["referenced_workflows"] = self.run["referenced_workflows"]
        self.dispatch(key, "base", 1, ENGINE="a"*40)

    def test_same_id_in_two_groups_is_ambiguous(self):
        # A configured and an automatic probe can describe the same Python finding.
        # Build an internally consistent second group with the same report.
        from undertow.publication import encode
        reference = self.two_findings()
        with zipfile.ZipFile(io.BytesIO(self.data)) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        index = json.loads(files["plan.json"])
        plan = index["plan"]
        configured = copy.deepcopy(plan["groups"][0])
        for case in configured["cases"]:
            case["sources"] = ["configured"]
        plan["configuration_sha256"] = "a"*64
        plan["groups"].insert(0, configured)
        index["plan_sha256"] = digest(encode(plan))
        index["receipt_sha256"] *= 2
        index["results"].append(dict(index["results"][0], path="additional/1"))
        settings = json.loads(files["review.json"])["configuration_sha256"]
        index["results"][0]["binding_sha256"] = digest(encode([configured, settings]))
        index["coverage"] = dict(index["coverage"], planned=4, attempted=4, comparable=4,
                                 counts={"confirmed_difference": 4})
        files["plan.json"] = encode(index)
        for name in ("report.json", "environment.json", "review.json"):
            files["additional/1/" + name] = files[name]
        key = self.upload_files(files, reference)
        self.assertIn("supported finding", self.dispatch(key, "head", 1))
