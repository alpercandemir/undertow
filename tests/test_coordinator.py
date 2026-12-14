"""Run the public coordinator against the basic and full v1 fixtures."""

from pathlib import Path
import sys

from fixtures import GitReviewTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.coordinator import replay, verify_and_save
from undertow.git import snapshots
from undertow.protocol import Adapter


class ReplayTests(GitReviewTest):
    def test_divergent_observations_of_one_revision_cannot_be_a_finding(self):
        revision = self.commit({"value.json": "0"}, "Stock")
        adapter = Adapter([sys.executable, "-IB", ROOT / "protocol/fixture.py"])
        plan = {"scenario": {"id": "stock", "definition": {"file": "value.json"}},
                "cases": [{"id": "count", "input": None}]}
        with snapshots(self.worktree, revision, revision) as trees:
            # Simulate a persistent environment difference between copies.
            (trees["head"].path / "value.json").write_text("false")
            result = replay(adapter, trees, [plan])
        self.assertEqual(result.findings, [])
        self.assertEqual(result.status, "unavailable")
        case, = result.comparisons
        self.assertEqual(case["disposition"], "unconfirmed")
        self.assertIn("same revision", case["reason"])

    def test_basic_adapter_confirms_a_typed_change_in_the_committed_files(self):
        self.comparison({"value.json": "0"}, {"value.json": "false"})
        (self.worktree / "value.json").write_text("null")
        adapter = Adapter([sys.executable, "-IB", ROOT / "protocol/fixture.py"])
        scenario = {"id": "stock", "definition": {"file": "value.json"}}
        case = {"id": "count", "input": None}
        with snapshots(self.worktree, self.base, self.head) as trees:
            result = replay(adapter, trees, [{"scenario": scenario, "cases": [case]}])
        self.assertEqual(result.status, "observed_difference")
        finding, = result.findings
        self.assertEqual((finding["scenario"], finding["case"]), (scenario, case))
        self.assertEqual(finding["base"], {"revision": self.base, "observation": {"returned": 0}})
        self.assertIs(type(finding["base"]["observation"]["returned"]), int)
        self.assertEqual(finding["head"]["revision"], self.head)
        self.assertIs(finding["head"]["observation"]["returned"], False)
        self.assertEqual(result.comparisons[0]["evidence_id"], finding["evidence_id"])
        self.assertEqual(result.comparisons[0]["disposition"], "confirmed_difference")

    def test_unavailable_cases_never_compare_even_if_the_reason_repeats(self):
        self.comparison({"value.json": "0"}, {"value.json": "false"})
        worker = self.directory / "adapter.py"
        worker.write_text("""import json, sys
from pathlib import Path
request, response = map(Path, sys.argv[1:])
frame = json.loads(request.read_bytes())
result = {"operations": ["execute"]}
if frame["operation"] == "execute":
    result = {"revision": frame["params"]["revision"], "scenario_id": "missing",
              "cases": [{"id": "a", "outcome": {"unavailable": "missing data"}}]}
del frame["params"], frame["timeout_ms"]
response.write_text(json.dumps(dict(frame, result=result)))
""")
        adapter = Adapter([sys.executable, "-IB", worker])
        plan = {"scenario": {"id": "missing", "definition": {}}, "cases": [{"id": "a", "input": 0}]}
        with snapshots(self.worktree, self.base, self.head) as trees:
            result = replay(adapter, trees, [plan])
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.comparisons[0]["disposition"], "unavailable")
        self.assertIn("missing data", result.comparisons[0]["reason"])

    def test_discovery_and_execution_requests_each_have_at_most_eight_seconds(self):
        self.comparison({"value.json": "0"}, {"value.json": "false"})
        worker = self.directory / "record.py"
        worker.write_text("""import json, runpy, sys
from pathlib import Path
request = json.loads(Path(sys.argv[-2]).read_bytes())
with Path(__file__).with_suffix(".log").open("a") as log:
    print(request["operation"], request["timeout_ms"], file=log)
runpy.run_path(sys.argv[1], run_name="__main__")
""")
        adapter = Adapter([sys.executable, "-IB", worker, ROOT / "protocol/fixture.py", "--full"])
        with snapshots(self.worktree, self.base, self.head) as trees:
            result = replay(adapter, trees)
        self.assertEqual(result.status, "no_observed_difference")
        operations = set()
        for line in worker.with_suffix(".log").read_text().splitlines():
            operation, timeout = line.split()
            if operation in ("discover", "execute"):
                operations.add(operation)
                self.assertGreater(int(timeout), 0)
                self.assertLessEqual(int(timeout), 8000, operation)
        self.assertEqual(operations, {"discover", "execute"})

    def test_discovery_uses_advertised_capabilities_when_cases_are_omitted(self):
        self.comparison({"value.json": "0"}, {"value.json": "false"})
        adapter = Adapter([sys.executable, "-IB", ROOT / "protocol/fixture.py", "--full"])
        with snapshots(self.worktree, self.base, self.head) as trees:
            result = replay(adapter, trees)
        self.assertEqual(result.status, "no_observed_difference")
        self.assertEqual([item["case"]["id"] for item in result.comparisons], ["count", "enabled"])

    def test_only_matching_proofs_save_the_exact_draft(self):
        self.comparison({"value.json": "0"}, {"value.json": "false"})
        adapter = Adapter([sys.executable, "-IB", ROOT / "protocol/fixture.py", "--full"])
        plan = {"scenario": {"id": "stock", "definition": {"file": "value.json"}},
                "cases": [{"id": "count", "input": 1}]}
        with snapshots(self.worktree, self.base, self.head) as trees:
            finding, = replay(adapter, trees, [plan]).findings
            choice = {"side": "head", "finding": finding}
            draft = adapter.call("generate", expectation=choice)["draft"]
            wrong = {**finding, "base": {**finding["base"], "observation": {"returned": 1}}}
            record = verify_and_save(adapter, trees, dict(choice, finding=wrong), draft, self.output)
            self.assertFalse(record["verified"])
            self.assertFalse(self.output.exists())
            record = verify_and_save(adapter, trees, choice, draft, self.output)
        self.assertTrue(record["verified"])
        self.assertEqual(self.output.read_bytes(), draft["source"].encode())
