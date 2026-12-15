"""Contracts at the consumer and reusable workflow boundaries."""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
CALLER = ROOT / "docs/examples/undertow-pr.yml"
WORKFLOWS = ROOT / ".github/workflows"


def workflow(path):
    return yaml.load(path.read_text(), Loader=yaml.BaseLoader)


class Distribution(unittest.TestCase):
    def test_one_file_calls_both_workflows_at_one_revision(self):
        caller = workflow(CALLER)
        self.assertEqual(set(caller["jobs"]), {"review", "adopt"})
        revisions = set()
        for name, job in caller["jobs"].items():
            path, revision = job["uses"].rsplit("@", 1)
            self.assertEqual(path, f"alpercandemir/undertow/.github/workflows/{name}.yml")
            self.assertRegex(revision, "^[0-9a-f]{40}$")
            revisions.add(revision)
            self.assertNotIn("secrets", job)
            self.assertEqual(set(workflow(WORKFLOWS / f"{name}.yml")["on"]), {"workflow_call"})
        self.assertEqual(len(revisions), 1)

    def test_only_supported_internal_pr_events_can_start_execution(self):
        caller = workflow(CALLER)
        self.assertEqual(set(caller["on"]), {"pull_request", "workflow_dispatch"})
        actions = ["opened", "reopened", "synchronize"]
        self.assertCountEqual(caller["on"]["pull_request"]["types"], actions)
        review = workflow(WORKFLOWS / "review.yml")
        guard = ("github.event_name == 'pull_request' && "
                 "github.event.pull_request.head.repo.full_name == github.repository")
        self.assertEqual(caller["jobs"]["review"]["if"], guard)
        self.assertEqual(set(review["jobs"]), {"review", "publish"})
        self.assertEqual(review["jobs"]["review"]["if"],
                         guard + """ && contains(fromJSON('["opened","reopened","synchronize"]'), github.event.action)""")
        self.assertEqual(caller["jobs"]["review"]["concurrency"], {
            "group": "undertow-review-${{ github.event.pull_request.number }}",
            "cancel-in-progress": "true",
        })

    def test_runtime_and_engine_come_from_pinned_sources(self):
        steps = workflow(WORKFLOWS / "review.yml")["jobs"]["review"]["steps"]
        for step in steps:
            if "uses" in step:
                self.assertRegex(step["uses"], r"^actions/[a-z-]+@[0-9a-f]{40}$")
        tools = {s["uses"].split("@")[0]: s["with"] for s in steps if "uses" in s}
        self.assertEqual(tools["actions/setup-python"]["python-version"], "3.12.16")
        self.assertEqual(tools["actions/setup-node"]["node-version"], "24.24.0")
        install = next(s for s in steps if s.get("id") == "install")
        self.assertRegex(install["env"]["REVISION"], "^[0-9a-f]{40}$")
        self.assertIn("git+https://github.com/alpercandemir/undertow.git@$REVISION", install["run"])
        self.assertNotIn("REQUIREMENTS", install["run"])
        review = next(s for s in steps if s.get("id") == "review")
        self.assertEqual(review["env"]["REQUIREMENTS"], "${{ inputs.requirements }}")

    def test_permissions_and_manual_contract(self):
        caller = workflow(CALLER)
        self.assertEqual(caller["permissions"], {})
        review = workflow(WORKFLOWS / "review.yml")
        self.assertEqual(caller["jobs"]["review"]["permissions"],
                         {"contents": "read", "actions": "read", "pull-requests": "write"})
        publisher = review["jobs"]["publish"]
        self.assertEqual(publisher["permissions"], caller["jobs"]["review"]["permissions"])
        self.assertEqual(publisher["needs"], "review")
        self.assertEqual(publisher["continue-on-error"], "true")
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", publisher["if"])
        self.assertEqual(publisher["concurrency"]["cancel-in-progress"], "false")
        checkout = publisher["steps"][1]["with"]
        self.assertEqual(checkout["repository"], "alpercandemir/undertow")
        self.assertRegex(checkout["ref"], "^[a-f0-9]{40}$")
        self.assertEqual(checkout["persist-credentials"], "false")
        self.assertEqual(review["permissions"], {})
        self.assertEqual(review["jobs"]["review"]["permissions"], {"contents": "read"})
        dispatch = caller["on"]["workflow_dispatch"]["inputs"]
        self.assertEqual(dispatch["finding"]["type"], "string")
        self.assertEqual(dispatch["choice"]["type"], "choice")
        self.assertEqual(dispatch["choice"]["default"], "skip")
        self.assertEqual(dispatch["choice"]["options"], ["skip", "base", "head"])
        job = caller["jobs"]["adopt"]
        adopt = workflow(WORKFLOWS / "adopt.yml")
        reads = {"actions": "read", "contents": "read", "pull-requests": "read"}
        self.assertIn("commit one test", dispatch["choice"]["description"])
        self.assertEqual(job["permissions"], dict(reads, contents="write"))
        self.assertEqual(adopt["permissions"], {})
        self.assertNotIn("concurrency", job)
        self.assertEqual(set(adopt["jobs"]), {"verify", "write", "refuse"})
        writer = adopt["jobs"]["write"]
        self.assertEqual(writer["permissions"], dict(reads, contents="write"))
        self.assertEqual(writer["needs"], "verify")
        self.assertEqual(writer["concurrency"], {
            "group": "undertow-write-${{ github.repository }}-${{ needs.verify.outputs.pr }}",
            "cancel-in-progress": "false"})
        self.assertIn("needs.verify.outputs.artifact", writer["if"])
        guard, load, commit = writer["steps"]
        self.assertIn("started_at", guard["run"])
        self.assertEqual(load["with"]["repository"], "alpercandemir/undertow")
        self.assertEqual(load["with"]["ref"], checkout["ref"])
        self.assertEqual(load["with"]["persist-credentials"], "false")
        self.assertIn("undertow.writer", commit["run"])
        self.assertNotIn("${{", commit["run"])
        self.assertEqual(commit["env"]["ENGINE"], checkout["ref"])
        preview = adopt["jobs"]["verify"]
        self.assertEqual(job["if"], "github.event_name == 'workflow_dispatch'")
        self.assertIn("github.ref == format('refs/heads/{0}', github.event.repository.default_branch)", preview["if"])
        self.assertEqual(preview["permissions"], reads)
        self.assertEqual(adopt["jobs"]["refuse"].get("permissions", {}), {})
        clock, load, decide, *steps = preview["steps"]
        self.assertIn("UNDERTOW_STARTED", clock["run"])
        for step in steps:
            self.assertIn("steps.decision.outputs.pr", step["if"])
            self.assertNotIn("GH_TOKEN", step.get("env", {}))
        self.assertEqual(steps[0]["with"]["persist-credentials"], "false")
        self.assertEqual(steps[0]["with"]["fetch-depth"], "0")
        self.assertIn("undertow.adoption", next(s["run"] for s in steps if s.get("id") == "verify"))
        self.assertEqual(load["with"]["repository"], "alpercandemir/undertow")
        self.assertEqual(load["with"]["persist-credentials"], "false")
        self.assertEqual(load["with"]["ref"], checkout["ref"])
        self.assertEqual(decide["env"]["ENGINE"], checkout["ref"])
        self.assertNotIn("${{", decide["run"])
        self.assertIn("undertow.decision", decide["run"])
        self.assertIn("undertow-review-${{ github.run_attempt }}-${{ steps.comparison.outputs.artifact-id }}-"
                      "${{ steps.comparison.outputs.artifact-digest }}",
                      [step.get("name") for step in review["jobs"]["review"]["steps"]])
        for key in ("finding", "choice"):
            self.assertEqual(dispatch[key]["required"], "true")
            self.assertEqual(job["with"][key], "${{ inputs." + key + " }}")
            self.assertEqual(adopt["on"]["workflow_call"]["inputs"][key],
                             {"type": "string", "required": "true"})

    def test_previous_callers_can_omit_or_supply_requirements(self):
        for name in ("undertow", "review"):
            call = workflow(WORKFLOWS / f"{name}.yml")["on"]["workflow_call"]
            requirements = call["inputs"]["requirements"]
            self.assertEqual(requirements["type"], "string")
            self.assertEqual(requirements["default"], "")
            self.assertFalse(any(i.get("required") == "true" for i in call["inputs"].values()))
            self.assertNotIn("secrets", call)

    def test_promotion_requires_ci_compatibility_and_explicit_approval(self):
        release = workflow(WORKFLOWS / "release.yml")
        self.assertEqual(release["permissions"], {"contents": "read"})
        jobs = release["jobs"]
        self.assertEqual(jobs["ci"]["uses"], "./.github/workflows/ci.yml")
        self.assertIn("workflow_call", workflow(WORKFLOWS / "ci.yml")["on"])
        self.assertEqual(jobs["candidate"]["needs"], "ci")
        publish = jobs["publish"]
        self.assertEqual(publish["needs"], "candidate")
        self.assertEqual(publish["environment"], "release")
        self.assertEqual(publish["permissions"], {})
        self.assertIn("github.event_name == 'workflow_dispatch'", publish["if"])
        self.assertIn("inputs.approve_sha == github.sha", publish["if"])
        self.assertIn("needs.candidate.outputs.digest", publish["if"])
