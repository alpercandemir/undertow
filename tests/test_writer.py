"""GitHub transport boundary backed by real Git objects and atomic ref updates."""

import base64
import io
import json
import re
import subprocess
import zipfile

import test_adoption
from undertow.feedback import digest


class Writer(test_adoption.AdoptionFixture):
    def prepare(self):
        key = self.payment()
        self.proof = self.verify(key, "base")
        self.manual_env, self.fetch = self.inputs(key, "base")
        self.git("update-ref", "refs/heads/fee", self.head)
        self.ref = "refs/heads/fee"
        self.protected = False
        self.mutations.clear()
        self.new_commits = []
        self.interrupt = None
        self.upload()

    def upload(self, extra=None):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("proof.json", json.dumps(self.proof))
            archive.writestr("test.txt", self.data_bytes)
            if extra:
                archive.writestr(extra, "unexpected")
        self.bundle = buffer.getvalue()
        sha = digest(self.bundle)
        self.manual_env.update(PROOF_ID="78", PROOF_DIGEST=sha)
        self.proof_info = dict(id=78, name="undertow-proof-1", expired=False,
                               size_in_bytes=len(self.bundle), digest="sha256:" + sha,
                               workflow_run=dict(id=self.dispatch_id, repository_id=8, head_repository_id=8, head_sha=self.target))
        self.verify_job = dict(name="adopt / verify", run_id=self.dispatch_id, run_attempt=1, head_sha=self.target,
                               conclusion="success", steps=[
                                   dict(name="Verify the selected test", conclusion="success"),
                                   dict(name="Save the test and proof", conclusion="success"),
                                   dict(name="undertow-proof-1-78-" + sha, conclusion="success")])

    def objects(self, revision):
        paths = self.git("ls-tree", "-r", revision).splitlines()
        result = []
        for line in paths:
            left, path = line.split("\t")
            mode, kind, oid = left.split()
            result.append(dict(path=path, mode=mode, type=kind, sha=oid, size=int(self.git("cat-file", "-s", oid))))
        return {"sha": self.git("rev-parse", revision + "^{tree}"), "truncated": False, "tree": result}

    def commit_on_branch(self, payload):
        self.mutations.append(payload)
        values = payload["variables"]["input"]
        self.assertEqual(values["branch"], {"repositoryNameWithOwner": self.repo, "branchName": "fee"})
        self.assertEqual(set(values["fileChanges"]), {"additions"})
        addition, = values["fileChanges"]["additions"]
        parent = values["expectedHeadOid"]
        self.assertEqual(parent, self.head)
        if self.interrupt == "deny":
            raise PermissionError("PRIVATE")
        if self.interrupt == "race":
            self.git("update-ref", self.ref, self.target, self.head)
        if self.git("rev-parse", self.ref) != parent:
            return {"errors": [{"message": "stale"}]}
        env = dict(self.env, GIT_INDEX_FILE=str(self.directory / "server.index"))

        def git(*args, data=b""):
            return subprocess.check_output(["git", *args], cwd=self.worktree, input=data, env=env).decode().strip()

        git("read-tree", parent)
        blob = git("hash-object", "-w", "--stdin", data=base64.b64decode(addition["contents"], validate=True))
        git("update-index", "--add", "--cacheinfo", "100644", blob, addition["path"])
        message = values["message"]["headline"]
        commit = git("commit-tree", git("write-tree"), "-p", parent, "-m", message)
        git("update-ref", self.ref, commit, parent)
        self.new_commits.append(commit)
        self.pr["head"]["sha"] = commit
        if self.interrupt == "lost":
            raise TimeoutError("PRIVATE")
        return {"data": {"createCommitOnBranch": {"commit": {"oid": commit}}}}

    def server(self, method, path, payload=None):
        if method == "POST" and path == "/graphql":
            return self.commit_on_branch(payload)
        self.assertEqual(method, "GET")
        route = path.removeprefix(f"/repos/{self.repo}")
        if route == f"/actions/runs/{self.dispatch_id}/attempts/1/jobs?per_page=100":
            return {"total_count": 1, "jobs": [self.verify_job]}
        if route == "/actions/artifacts/78":
            return self.proof_info
        if route == "/actions/artifacts/78/zip":
            return self.bundle
        if route.startswith("/git/trees/"):
            return self.objects(route.split("/")[3].split("?")[0])
        if route.startswith("/git/blobs/"):
            oid = route.split("/")[-1]
            data = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=self.worktree)
            return dict(sha=oid, encoding="base64", content=base64.b64encode(data).decode())
        if route == "/branches/fee":
            return dict(name="fee", protected=self.protected, commit=dict(sha=self.git("rev-parse", self.ref)))
        if route.startswith("/git/commits/"):
            oid = route.split("/")[-1]
            return dict(sha=oid, parents=[dict(sha=p) for p in self.git("log", "-1", "--format=%P", oid).split()],
                        tree=dict(sha=self.git("rev-parse", oid + "^{tree}")), message=self.git("log", "-1", "--format=%B", oid))
        if route.startswith("/actions/runs?head_sha="):
            return dict(total_count=0, workflow_runs=[])
        return self.api(method, path, payload)

    def write(self, expected=0):
        from undertow.writer import deliver
        status, summary = deliver(self.manual_env, self.server, self.fetch)
        self.assertEqual(status, expected, summary)
        self.assertNotIn("PRIVATE", summary)
        return summary

    def test_one_conditional_addition_to_the_original_branch(self):
        self.prepare()
        summary = self.write()
        commit, = self.new_commits
        self.assertEqual(self.git("rev-parse", "fee^"), self.head)
        self.assertEqual(self.git("diff", "--name-status", self.head, commit), "A\t" + self.proof["path"])
        self.assertEqual(self.git("show", "fee:" + self.proof["path"]), self.data_bytes.decode().strip())
        for value in (commit, "artifacts/78", "Project CI", "fix"):
            self.assertIn(value, summary)
        self.write(expected=1)
        self.assertEqual(len(self.mutations), 1)

    def test_atomic_race_between_last_read_and_commit(self):
        self.prepare()
        self.interrupt = "race"
        self.write(1)
        self.assertEqual(self.git("rev-parse", self.ref), self.target)
        self.assertEqual(len(self.mutations), 1)
        self.assertEqual(self.new_commits, [])

    def test_lost_reply_is_resolved_from_the_tree_without_a_second_write(self):
        self.prepare()
        self.interrupt = "lost"
        self.assertIn("Added one test", self.write())
        self.write(1)
        self.assertEqual(len(self.new_commits), 1)
        self.assertEqual(len(self.mutations), 1)

    def test_denied_write_has_no_fallback(self):
        self.prepare()
        self.interrupt = "deny"
        self.assertIn("unconfirmed", self.write(1))
        self.assertEqual(self.git("rev-parse", self.ref), self.head)
        self.assertEqual(len(self.mutations), 1)

    def test_wrong_job_expiry_protected_branch_and_permission_loss(self):
        self.prepare()
        for item, field, value in (
                (self.manual_env, "CHOICE", "head"), (self.manual_env, "GITHUB_RUN_ATTEMPT", "2"),
                (self.verify_job, "name", "adopt / other"), (self.verify_job, "run_attempt", 2),
                (self.verify_job["steps"][0], "conclusion", "skipped"),
                (self.verify_job["steps"][-1], "name", "replaced"),
                (self.proof_info, "expired", True), (self.proof_info["workflow_run"], "head_sha", self.head),
                (self.info, "expired", True), (self.pr["base"], "sha", self.base),
                (self.pr, "state", "closed"), (self.grant, "permission", "read")):
            original = item[field]
            with self.subTest(field=field):
                item[field] = value
                self.write(1)
                item[field] = original
        self.protected = True
        self.write(1)
        self.assertEqual(self.mutations, [])

    def test_rehashed_wrong_test_path_receipt_observation_or_proof(self):
        self.prepare()
        for item, key, value in (
                (self.proof, "path", "../test_other.py"),
                (self.proof, "path", ".github/workflows/other.yml"),
                (self.proof, "path", "tests/test_existing.py"),
                (self.proof, "path", "tests/test_undertow_regression.py"),
                (self.proof["binding"], "dispatch", 204),
                (self.proof["binding"], "receipt", "d" * 64),
                (self.proof["binding"], "actor_id", 99),
                (self.proof["isolated"]["head"], "revision", self.base),
                (self.proof["isolated"]["base"], "status", "skipped"),
                (self.proof["placement"]["head"], "assertion_id", "unrelated"),
                (self.proof["placement"]["head"], "actual", {"returned": False}),
                (self.proof["placement"]["base"], "draft_sha256", "c" * 64)):
            original = item[key]
            with self.subTest(field=key):
                item[key] = value
                self.upload()
                self.write(1)
                item[key] = original
        self.upload(extra="../hidden")
        self.write(1)
        self.data_bytes += b"\nraise AssertionError()"
        self.proof["sha256"] = digest(self.data_bytes)
        for stage in ("isolated", "placement"):
            for side in ("base", "head"):
                self.proof[stage][side]["draft_sha256"] = digest(self.data_bytes)
        self.upload()
        self.write(1)
        self.assertEqual(self.mutations, [])

    def test_access_lost_during_proof_download(self):
        self.prepare()
        server = self.server

        def revoke(method, path, payload=None):
            result = server(method, path, payload)
            if path.endswith("/78/zip"):
                self.grant["permission"] = "read"
            return result
        self.server = revoke
        self.write(1)
        self.assertEqual(self.mutations, [])

    def test_competing_choice_stales_then_a_fresh_review_can_add_another_finding(self):
        self.history({"price.py": "def fee(x: bool): return 0", "tests/test_old.py": test_adoption.EXISTING},
                     {"price.py": "def fee(x: bool): return False"})
        self.job()
        first, later = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())
        self.proof = self.verify(first, "head")
        self.manual_env, self.fetch = self.inputs(first, "head")
        self.ref = "refs/heads/fee"
        self.git("update-ref", self.ref, self.head)
        self.protected = False
        self.mutations.clear()
        self.new_commits = []
        self.interrupt = None
        self.upload()
        self.write()
        self.manual_env["FINDING"] = later
        self.write(1)
        self.assertEqual(len(self.new_commits), 1)
        self.head = self.new_commits[0]
        self.review_id += 1
        self.dispatch_id += 1
        self.job(name="another")
        self.comments.clear()
        self.run["status"] = "in_progress"
        keys = re.findall(r"`(ut1\.[a-f0-9.]+)`", self.publish())
        self.assertNotEqual(later, keys[1])
        self.proof = self.verify(keys[1], "base", name="another-dispatch")
        self.assertEqual(self.proof["isolated"]["head"]["actual"], {"returned": False})
        self.manual_env, self.fetch = self.inputs(keys[1], "base")
        self.upload()
        self.write()
        self.assertEqual(len(self.new_commits), 2)
        self.assertEqual(len(self.git("diff", "--name-only", "fee~2", "fee").splitlines()), 2)

    def test_lost_mutation_and_first_tree_read_retry_only_reads(self):
        from undertow.writer import deliver
        self.prepare()
        self.interrupt = "lost"
        attempts = []

        def unreliable(method, path, payload=None):
            if self.new_commits and path.endswith("/git/commits/" + self.new_commits[0]):
                attempts.append(method)
                if len(attempts) == 1:
                    raise TimeoutError("PRIVATE")
            return self.server(method, path, payload)

        status, body = deliver(self.manual_env, unreliable, self.fetch)
        self.assertEqual(status, 0, body)
        self.assertEqual(attempts, ["GET", "GET"])
        self.assertNotIn("PRIVATE", body)
        self.assertIn("reconciled", body)
        self.manual_env["GITHUB_RUN_ATTEMPT"] = "2"
        self.write(1)
        self.assertEqual(len(self.new_commits), 1)
        self.assertEqual(len(self.mutations), 1)
        self.assertEqual(self.git("diff", "--name-status", self.head, self.ref), "A\t" + self.proof["path"])
