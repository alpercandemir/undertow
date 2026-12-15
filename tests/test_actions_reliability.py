"""Exercise interruption, publication and recovery through the Actions boundaries."""

import json
import os
import select
import signal
import subprocess
import sys
import unittest

import test_automatic
import test_decision
import test_replay_comment
from fixtures import GitReviewTest
from undertow import publisher


class Interruption(GitReviewTest):
    def test_interrupted_large_review_and_replacement(self):
        gate = self.directory / "started"
        os.mkfifo(gate)
        source = "def fee(x: int): return 0 if x >= 100 else 5"
        files = {f"m{i:02}.py": source for i in range(14)}
        files["m01.py"] = ("def fee(x: int):\n"
                           f"    with open({str(gate)!r}, 'w') as gate: gate.write('!')\n"
                           "    import time\n    time.sleep(30)\n    return x >= 100")
        test_automatic.Automatic.history(self, files, {k: v.replace(">=", ">") for k, v in files.items()})
        root = self.directory
        env = dict(self.env, PYTHONPATH=str(test_automatic.ROOT / "src"), RUNNER_TEMP=str(root),
                   GITHUB_STEP_SUMMARY=str(root / "summary"), GITHUB_OUTPUT=str(root / "outputs"),
                   HEAD_SHA=self.head)
        reader = os.open(gate, os.O_RDWR | os.O_NONBLOCK)
        self.addCleanup(os.close, reader)
        with subprocess.Popen([sys.executable, "-PB", "-m", "undertow.actions", "review"],
                              cwd=self.worktree, env=env, stderr=subprocess.PIPE) as job:
            try:
                self.assertTrue(select.select([reader], [], [], 20)[0])
                self.assertEqual(os.read(reader, 1), b"!")
            finally:
                job.send_signal(signal.SIGINT)
                job.communicate(timeout=10)
        self.assertNotEqual(job.returncode, 0)
        review = root / "undertow-review"
        self.assertEqual(json.loads((review / "report.json").read_bytes())["coverage"]["comparable"], 3)
        self.assertTrue((review / "review.json").exists())
        self.assertFalse((review / "plan.json").exists())
        self.assertFalse((root / "outputs").exists())
        # The old publisher finishes its reads after a replacement push.
        old = test_replay_comment.PublisherAPI()
        old.setUp()
        old.context.head = old.job["head_sha"] = self.head
        replacement = self.git("commit-tree", self.head + "^{tree}", "-p", self.head, "-m", "replacement")
        self.git("update-ref", "refs/heads/fee", self.head)
        self.git("update-ref", "refs/heads/fee", replacement, self.head)
        old.pr["head"]["sha"] = replacement
        with self.assertRaises(ValueError):
            publisher.reconcile(old.context, "obsolete")
        self.assertEqual((old.comments, old.writes), ([], []))
        checkpoint = root / "checkpoint.json"
        self.assertTrue(checkpoint.exists(), "missing unfinished case identities on interruption")
        state = json.loads(checkpoint.read_bytes())
        self.assertEqual(state["head"], self.head)
        self.assertEqual(len(state["unfinished"]), 15)
        self.assertEqual(state["completed"], 1)


class Review(GitReviewTest):
    history = test_automatic.Automatic.history
    job = test_automatic.Automatic.job
    preview = test_automatic.FeedbackArchive.preview

    def test_first_comparable_is_observed_before_a_later_group_fails(self):
        source = "def fee(x: int): return 0 if x >= 100 else 5"
        self.history({"a.py": source, "b.py": source},
                     {"a.py": source.replace(">=", ">"), "b.py": "import absent_module\n" + source + "+1"})
        result = self.job()
        seconds = result["seconds"]
        self.assertIn("first_comparable", seconds)
        self.assertGreater(seconds["first_comparable"], seconds["dependencies"] + seconds["discovery"])
        self.assertLess(seconds["first_comparable"], seconds["review"])
        self.assertIn("3 unavailable", self.preview())

    def test_shared_deadline_preserves_earlier_results_and_blocks_selection(self):
        source = "def fee(x: int): return 0 if x >= 100 else 5"
        files = {k + ".py": source for k in "abc"}
        self.history(files, {k: v.replace(">=", ">") for k, v in files.items()})
        root = self.directory
        self.review = root / "undertow-review"
        env = dict(self.env, PYTHONPATH=str(test_automatic.ROOT / "src"), RUNNER_TEMP=str(root),
                   GITHUB_STEP_SUMMARY=str(root / "summary"), GITHUB_OUTPUT=str(root / "outputs"),
                   HEAD_SHA=self.head)
        # Jump the clock between groups, without sleeping or changing adapter clocks.
        script = """
import time, sys
from undertow import actions, budget
from types import SimpleNamespace
real = time.monotonic
budget.time = SimpleNamespace(time=time.time, monotonic=lambda: real() + (481 if (actions.OUTPUT / 'review.json').exists() else 0))
sys.exit(actions.main())
"""
        result = subprocess.run([sys.executable, "-PB", "-c", script, "review"], cwd=self.worktree,
                                env=env, capture_output=True, timeout=30)
        index = json.loads((self.review / "plan.json").read_bytes())
        self.assertEqual(index["coverage"]["comparable"], 3)
        self.assertEqual(index["coverage"]["counts"]["not_evaluated"], 6)
        self.assertEqual(result.returncode, 1)
        self.assertIn("complete=true", (root / "outputs").read_text())
        self.assertIn("6 skipped cases", self.preview())
        self.assertIn("number 5", self.preview())
        self.assertNotIn("ut1.", self.preview())
        for i in (1, 2):
            report = json.loads((self.review / f"additional/{i}/report.json").read_bytes())
            self.assertEqual([c["id"] for c in report["cases"]], ["auto_1", "auto_2", "auto_3"])
            self.assertTrue(all("deadline" in c["reason"] for c in report["cases"]))


class Permission(test_decision.DecisionFixture):
    def test_timeout_keeps_finding_without_offering_or_accepting_a_choice(self):
        source = "def fee(x: int): return 0 if x >= 100 else 5"
        self.history({"pay.py": source, "slow.py": "import time; time.sleep(2)"},
                     {"pay.py": source.replace(">=", ">")},
                     {"undertow.yml": "version: 1\nname: slow\ncommand: [python3, ./slow.py]\n"
                                      "timeout_ms: 50\ncases: {one: 0}"})
        index = self.job()
        body = self.publish()
        self.assertIn("1 unavailable", body)
        self.assertIn("number 5", body)
        self.assertNotIn("ut1.", body)
        key = f'ut1.3.101.1.51.{publisher.digest(self.data)}.{index["results"][1]["findings"][0]}'
        self.dispatch(key, "head", expected=1)


class WorkflowLimits(unittest.TestCase):
    def test_job_chain_leaves_time_for_handoff_and_checks_age_before_checkout(self):
        from test_actions_distribution import workflow, WORKFLOWS
        for name, first, last in (("review", "review", "publish"), ("adopt", "verify", "write")):
            jobs = workflow(WORKFLOWS / f"{name}.yml")["jobs"]
            self.assertLess(sum(int(jobs[j]["timeout-minutes"]) for j in (first, last)), 15)
            self.assertIn("UNDERTOW_STARTED", jobs[first]["steps"][0]["run"])
            guard = jobs[last]["steps"][0]
            self.assertIn("started_at", guard["run"])
            self.assertIn("GITHUB_RUN_ATTEMPT", guard["run"])
            self.assertIn("UNDERTOW_STARTED", guard["run"])
            self.assertNotIn("uses", guard)
            for step in jobs[first]["steps"]:
                if "actions/upload-artifact" in step.get("uses", ""):
                    self.assertLessEqual(int(step["timeout-minutes"]), 1)

    def test_transport_refuses_empty_token_and_late_mutation(self):
        from unittest.mock import patch
        from undertow import budget
        with patch.dict(os.environ, GH_TOKEN=""), patch("undertow.publisher.read", return_value=b"{}") as send:
            with self.assertRaises(ValueError):
                publisher.github("GET", "/repos/example/store")
            os.environ["GH_TOKEN"] = "fixture"
            with budget.invocation(59):
                with self.assertRaises(budget.Expired):
                    publisher.github("POST", "/graphql", {"query": "fixture"})
            send.assert_not_called()


class Recovery(test_decision.DecisionFixture):
    def test_late_truncated_expired_or_throttled_download_preserves_feedback(self):
        import contextlib
        import io
        from urllib.error import HTTPError
        reference = self.two_findings()
        old = self.comments[0]["body"]
        self.run["status"] = "in_progress"
        event = dict(repository=self.project, number=3, action="opened", pull_request=self.pr)
        inputs = dict(ENGINE=self.engine, ARTIFACT_ID="51", DIGEST=publisher.digest(self.data),
                      KIND="review", RESULT="success")
        for fault in ("late", "truncated", "expired", 429, 403):
            self.pr["head"]["sha"] = self.head
            calls = []

            def api(method, path, payload=None):
                if path.endswith("/artifacts/51") and fault == "expired":
                    return dict(self.info, expired=True)
                if path.endswith("/zip"):
                    calls.append(method)
                    if fault == "late":
                        self.pr["head"]["sha"] = "d" * 40
                    if fault == "truncated":
                        return self.data[:-1]
                    if isinstance(fault, int):
                        raise HTTPError("PRIVATE", fault, "PRIVATE", {}, None)
                return self.api(method, path, payload)

            ctx = publisher.Context(self.repo, 101, 1, event, api)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                result = publisher.publish(ctx, inputs, lambda *args: None)
            self.assertEqual(result, ("unavailable", ""))
            self.assertNotIn("PRIVATE", log.getvalue())
            self.assertLessEqual(len(calls), 1)
            self.assertEqual(self.mutations, ["POST"])
            self.assertEqual(self.comments[0]["body"], old)
        self.run["status"] = "completed"
        self.dispatch(reference, "head")

    def test_two_merge_bases_do_not_start_a_comparison(self):
        root = self.commit({"a": "1"}, "root")
        first = self.commit({"a": "2"}, "first")
        tree = root + "^{tree}"
        second = self.git("commit-tree", tree, "-p", root, "-m", "second")
        self.head = self.git("commit-tree", tree, "-p", first, "-p", second, "-m", "head")
        target = self.git("commit-tree", tree, "-p", second, "-p", first, "-m", "target")
        self.git("update-ref", "HEAD", target)
        self.assertCountEqual(self.git("merge-base", "--all", target, self.head).splitlines(), [first, second])
        self.assertIn("Review unavailable", self.job(expected=1))
        self.assertFalse(self.review.exists())

    def test_no_runner_marker_in_evidence_or_output(self):
        source = ("import os\ndef fee(x: bool):\n    print('PRIVATE_STREAM')\n"
                  "    return os.getenv('GH_TOKEN') or os.getenv('UNDERTOW_STARTED') or 1")
        self.env["GH_TOKEN"] = "PRIVATE_FIXTURE"
        self.history({"payment.py": source}, {"payment.py": source.replace("or 1", "or 2")})
        self.job()
        self.assertIn("number 2", self.publish())
        for path in self.review.rglob("*"):
            if path.is_file():
                self.assertNotIn(b"PRIVATE", path.read_bytes())


class Handoff(GitReviewTest):
    def test_transition_age_and_missing_identity_fail_closed_before_checkout(self):
        from test_actions_distribution import workflow, WORKFLOWS
        tools = self.directory / "bin"
        tools.mkdir()
        for name, command in {
                "timeout": 'shift; exec "$@"',
                "gh": 'echo "$STAMP"',
                "date": 'if [ "$1" = -ud ]; then echo 1000; else echo "$NOW"; fi'}.items():
            path = tools / name
            path.write_text("#!/bin/sh\n" + command)
            path.chmod(0o755)
        for workflow_name, job in (("review", "publish"), ("adopt", "write")):
            step = workflow(WORKFLOWS / (workflow_name + ".yml"))["jobs"][job]["steps"][0]
            for age, stamp, success in [(659, "2026-12-15T10:00:00Z", True), (660, "2026-12-15T10:00:00Z", False),
                                        (-1, "2026-12-15T10:00:00Z", False), (100, "", False)]:
                self.output.write_text("")
                env = dict(PATH=str(tools), GH_TOKEN="fixture", STAMP=stamp, NOW=str(1000 + age),
                           GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID="101", GITHUB_REPOSITORY="example/store",
                           GITHUB_ENV=str(self.output), GITHUB_STEP_SUMMARY=str(self.directory / "summary"))
                result = subprocess.run(["/bin/bash", "-c", step["run"]], env=env, timeout=5)
                self.assertEqual(result.returncode == 0, success, (age, stamp))
                self.assertEqual("UNDERTOW_STARTED=1000" in self.output.read_text(), success)

    def test_slow_checkout_leaves_too_little_time_to_commit(self):
        from unittest.mock import patch
        from undertow import budget
        with patch.dict(os.environ, UNDERTOW_STARTED="1000", UNDERTOW_JOB_STARTED="1300"), \
                patch("time.time", return_value=1490), budget.invocation(840):
            with self.assertRaises(budget.Expired):
                budget.remaining(12, reserve=60)


class Cancelled(test_decision.DecisionFixture):
    def test_even_an_uploaded_archive_cannot_publish_after_cancellation(self):
        self.two_findings()
        self.comments.clear()
        self.mutations.clear()
        self.run["status"] = "in_progress"
        event = dict(repository=self.project, number=3, action="opened", pull_request=self.pr)
        inputs = dict(ENGINE=self.engine, ARTIFACT_ID="51", DIGEST=publisher.digest(self.data),
                      KIND="review", RESULT="cancelled")
        ctx = publisher.Context(self.repo, 101, 1, event, self.api)
        status, _ = publisher.publish(ctx, inputs, lambda *args: None)
        self.assertEqual(status, "unavailable")
        self.assertFalse(self.mutations)
