"""Public v1 adapter checks, including a reusable subprocess contract."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undertow.domain import same_observation, verified
from undertow.protocol import Adapter, ProtocolError, read_response, validate_request, validate_response

FIXTURE = [sys.executable, "-IB", str(ROOT / "protocol/fixture.py")]
BASE = "a" * 40
HEAD = "b" * 40
SCENARIO = {"id": "echo", "definition": {}}
CASES = [{"id": "count", "input": 0}, {"id": "enabled", "input": False}]


def choose(side):
    return {"side": side, "finding": {
        "scenario": {"id": "stock", "definition": {"file": "value.json"}},
        "case": CASES[0], "evidence_id": "c" * 64,
        "base": {"revision": BASE, "observation": {"returned": 0}},
        "head": {"revision": HEAD, "observation": {"returned": False}},
    }}


class AdapterContract(unittest.TestCase):
    command = FIXTURE

    @classmethod
    def setUpClass(cls):
        cls.adapter = Adapter(cls.command)

    def test_named_cases_preserve_identity_and_json_types(self):
        results = self.adapter.call("execute", revision=BASE, scenario=SCENARIO, cases=CASES)["cases"]
        self.assertEqual([item["id"] for item in results], ["count", "enabled"])
        self.assertIs(type(results[0]["outcome"]["returned"]), int)
        self.assertEqual(results[0]["outcome"]["returned"], 0)
        self.assertIs(results[1]["outcome"]["returned"], False)

    def test_discovery_returns_editable_cases_when_advertised(self):
        if "discover" in self.adapter.operations:
            result = self.adapter.call("discover", revision=BASE)
            self.assertIn({"scenario": SCENARIO, "cases": CASES}, result["suggestions"])
        else:
            with self.assertRaisesRegex(ProtocolError, "unsupported"):
                self.adapter.call("discover", revision=BASE)

    def test_generation_returns_only_a_draft_for_selected_evidence(self):
        if "generate" in self.adapter.operations:
            result = self.adapter.call("generate", expectation=choose("base"))
            self.assertEqual(result["evidence_id"], "c" * 64)
            self.assertTrue(result["draft"]["source"])
            self.assertNotIn("verified", result)
        else:
            with self.assertRaisesRegex(ProtocolError, "unsupported"):
                self.adapter.call("generate", expectation=choose("base"))

    def test_verification_requires_both_snapshots_for_each_choice(self):
        if "verify" not in self.adapter.operations:
            with self.assertRaisesRegex(ProtocolError, "unsupported"):
                self.adapter.call("verify")
            return

        for side in ("base", "head"):
            choice = choose(side)
            if "generate" in self.adapter.operations:
                draft = self.adapter.call("generate", expectation=choice)["draft"]
            else:
                expected = choice["finding"][side]["observation"]
                draft = {"source": json.dumps(expected), "assertion_id": "count"}
            record = {"expectation": choice, "draft": draft}
            for name, revision, value in (("base", BASE, "0"), ("head", HEAD, "false")):
                with tempfile.TemporaryDirectory() as snapshot:
                    (Path(snapshot) / "value.json").write_text(value)
                    record[name] = self.adapter.call("verify", snapshot=snapshot, revision=revision,
                                                     expectation=choice, draft=draft)
            self.assertTrue(verified(record), side)

    def test_null_is_a_present_result(self):
        result = self.adapter.call("execute", revision=HEAD, scenario=SCENARIO,
                                   cases=[{"id": "empty", "input": None}])
        self.assertEqual(result["cases"], [{"id": "empty", "outcome": {"returned": None}}])

    def test_unknown_protocol_cannot_execute_as_v1(self):
        with tempfile.TemporaryDirectory() as folder:
            request = Path(folder) / "request.json"
            response = Path(folder) / "response.json"
            request.write_text(json.dumps({
                "protocol_version": 2, "request_id": "future", "operation": "execute", "timeout_ms": 8000,
                "params": {"revision": BASE, "scenario": SCENARIO, "cases": CASES},
            }))
            run = subprocess.run([*self.command, request, response], cwd=folder, timeout=8,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 env={"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8"})
            if not run.returncode:
                result = json.loads(response.read_bytes())
                self.assertIn("error", result)
                self.assertNotIn("result", result)


class FullAdapterContract(AdapterContract):
    command = [*FIXTURE, "--full"]

    def test_advertises_individual_operations(self):
        self.assertEqual(self.adapter.operations, {"execute", "discover", "generate", "verify"})

    def test_stock_returns_the_snapshot_value_or_reports_why_it_could_not(self):
        with tempfile.TemporaryDirectory() as snapshot:
            params = {"snapshot": snapshot, "revision": HEAD, "scenario": choose("head")["finding"]["scenario"],
                      "cases": [CASES[0]]}
            with self.assertRaisesRegex(ProtocolError, "unavailable.*value.json"):
                self.adapter.call("execute", **params)
            (Path(snapshot) / "value.json").write_text("false")
            result = self.adapter.call("execute", **params)
            self.assertIs(result["cases"][0]["outcome"]["returned"], False)


def faulty(change):
    """Alter a real fixture response in the child before it exits."""
    return [sys.executable, "-IB", "-c", f"""
import json, runpy, sys, time
from pathlib import Path
sys.argv.pop(0)
runpy.run_path(sys.argv[0], run_name="__main__")
target = Path(sys.argv[-1])
response = json.loads(target.read_bytes())
if response["operation"] == "execute":
    result = response["result"]
    cases = result["cases"]
    {change}
    target.write_text(json.dumps(response), encoding="utf-8")
""", FIXTURE[-1]]


class CoordinatorTests(unittest.TestCase):
    def reject(self, change, reason):
        adapter = Adapter(faulty(change))
        with self.assertRaisesRegex(ProtocolError, reason):
            adapter.call("execute", revision=BASE, scenario=SCENARIO, cases=CASES)

    def test_wrong_revision_rejects_the_entire_batch(self):
        self.reject(f'result["revision"] = "{HEAD}"', "revision")

    def test_only_correlated_complete_batches_are_accepted(self):
        for change, diagnostic in [
            ('response["protocol_version"] = 2', "protocol_version"),
            ('response["protocol_version"] = 1.0', "protocol_version"),
            ('response["request_id"] = "stale"', "request_id"),
            ('response["operation"] = "discover"', "operation"),
            ('result["scenario_id"] = "other"', "scenario"),
            ('cases.pop()', "case"),
            ('cases[1]["id"] = "count"', "case"),
            ('cases[0]["id"] = "other"', "case"),
            ('cases.reverse()', "case"),
            ('cases[0].pop("outcome")', "response"),
            ('cases[0]["outcome"]["raised"] = "Error"', "response"),
            ('cases[0]["outcome"] = {"unsupported": " "}', "response"),
            ('cases[0]["outcome"] = {"exit": {"status": False}}', "response"),
        ]:
            with self.subTest(change=change):
                self.reject(change, diagnostic)

    def test_bad_file_or_worker_exit_invalidates_even_an_apparently_good_result(self):
        for change, diagnostic in [
            ("sys.exit(3)", "exit"),
            ("target.unlink(); sys.exit()", "missing"),
            ("target.write_bytes(b'{' + bytes(262144)); sys.exit()", "size"),
            ("target.write_bytes(b'broken'); sys.exit()", "JSON"),
            ("target.write_bytes(b'{\"key\":1,\"key\":2}'); sys.exit()", "duplicate"),
            ('cases[0]["outcome"]["returned"] = float("inf")', "JSON"),
        ]:
            with self.subTest(change=change):
                self.reject(change, diagnostic)

    def test_late_response_is_unavailable(self):
        adapter = Adapter(faulty("time.sleep(0.5)"))
        with self.assertRaisesRegex(ProtocolError, "deadline"):
            adapter.call("execute", timeout_ms=100, revision=BASE, scenario=SCENARIO, cases=CASES)

    def test_basic_adapter_requires_only_execution_and_refuses_other_operations(self):
        adapter = Adapter(FIXTURE)
        self.assertEqual(adapter.operations, {"execute"})
        for operation in ("discover", "generate", "verify", "unknown"):
            with self.subTest(operation=operation), self.assertRaisesRegex(ProtocolError, "unsupported"):
                adapter.call(operation)

    def test_worker_does_not_inherit_unrelated_environment_values(self):
        with tempfile.TemporaryDirectory() as folder:
            worker = Path(folder) / "adapter.py"
            worker.write_text(f"""import os, runpy
if 'UNDERTOW_PARENT_ONLY' in os.environ:
    raise SystemExit(1)
runpy.run_path({FIXTURE[-1]!r}, run_name='__main__')
""")
            with patch.dict(os.environ, UNDERTOW_PARENT_ONLY="marker"):
                adapter = Adapter([sys.executable, "-IB", worker])
                self.assertEqual(adapter.operations, {"execute"})


class WorkerRequestTests(unittest.TestCase):
    def test_production_workers_reject_malformed_requests_before_dispatch(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        source, target = folder / "request", folder / "response"
        valid = b'{"protocol_version":1,"request_id":"a","operation":"capabilities","timeout_ms":8000,"params":{}}'
        malformed = {
            "missing timeout": valid.replace(b'"timeout_ms":8000,', b''),
            "extra field": valid.replace(b'"params":{}', b'"params":{"extra":1}'),
            "duplicate key": valid.replace(b'"params":{}', b'"params":{},"params":{}'),
            "oversized": valid.ljust(262145),
            "unknown operation": valid.replace(b'capabilities', b'other'),
        }
        for name in ("python", "command", "javascript", "http"):
            worker = ROOT / "src/undertow" / name / "worker.py"
            for label, data in {"valid": valid, **malformed}.items():
                with self.subTest(worker=name, frame=label):
                    target.unlink(missing_ok=True)
                    source.write_bytes(data)
                    run = subprocess.run([sys.executable, "-IB", worker, source, target],
                                         cwd=folder, capture_output=True, timeout=8)
                    if label == "valid":
                        self.assertEqual(run.returncode, 0, run.stderr)
                        validate_response(json.loads(valid), read_response(target))
                    else:
                        self.assertNotEqual(run.returncode, 0)
                        self.assertFalse(target.exists())


class EvidenceTests(unittest.TestCase):
    def test_an_unavailable_side_cannot_establish_verification(self):
        record = {"expectation": choose("head"), "draft": {"source": "check", "assertion_id": "count"},
                  "base": {"unavailable": "timeout"}, "head": {"unavailable": "setup failed"}}
        self.assertFalse(verified(record))

    def test_nested_values_keep_their_types_independent_of_object_order(self):
        stock = {"returned": {"stock": [0], "price": None}}
        self.assertTrue(same_observation(stock, {"returned": {"price": None, "stock": [0]}}))
        self.assertFalse(same_observation(stock, {"returned": {"price": None, "stock": [False]}}))

    def test_verification_binds_both_revisions_to_the_same_assertion_and_recorded_outcome(self):
        expectation = choose("base")
        draft = {"source": "check", "assertion_id": "count"}
        proof = {"evidence_id": "c" * 64, "draft_sha256": hashlib.sha256(b"check").hexdigest(),
                 "assertion_id": "count"}
        passed = dict(proof, revision=BASE, status="pass")
        failed = dict(proof, revision=HEAD, status="assertion_failed", actual={"returned": False})
        record = dict(expectation=expectation, draft=draft, base=passed, head=failed)
        self.assertTrue(verified(record))
        for change in ({"revision": BASE}, {"actual": {"returned": 0}}, {"assertion_id": "other"},
                       {"draft_sha256": "d" * 64}, {"evidence_id": "e" * 64}, {"status": "unavailable"}):
            with self.subTest(change=change):
                self.assertFalse(verified(dict(record, head={**failed, **change})))


class MessageTests(unittest.TestCase):
    def test_wire_numbers_must_round_trip_in_observations_and_proofs(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "response"
        execution = (ROOT / "protocol/response.json").read_bytes()
        proof = json.dumps({"protocol_version": 1, "request_id": "check", "operation": "verify",
                            "result": {"revision": HEAD, "evidence_id": "c" * 64, "assertion_id": "count",
                                       "draft_sha256": hashlib.sha256(b"check").hexdigest(),
                                       "status": "assertion_failed", "actual": {"returned": None}}}).encode()
        for frame in (execution, proof):
            for token in (b"1e-500", b"0.10000000000000001", b"1e400"):
                with self.subTest(operation=json.loads(frame)["operation"], token=token):
                    path.write_bytes(frame.replace(b"null", token))
                    with self.assertRaisesRegex(ProtocolError, "round-trip"):
                        read_response(path)
        path.write_bytes(execution.replace(b"null", b"[0.10, 5e-324, 0, 0.0, false]"))
        response = read_response(path)
        validate_response(json.loads((ROOT / "protocol/request.json").read_bytes()), response)
        values = response["result"]["cases"][0]["outcome"]["returned"]
        self.assertEqual(json.dumps(values), "[0.1, 5e-324, 0, 0.0, false]")

    def test_published_pair_validates_and_preserves_non_return_outcomes(self):
        schema = json.loads((ROOT / "protocol/v1.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        request = json.loads((ROOT / "protocol/request.json").read_bytes())
        response = json.loads((ROOT / "protocol/response.json").read_bytes())
        for frame in (request, response):
            Draft202012Validator(schema).validate(frame)
        validate_request(request)
        validate_response(request, response)
        self.assertEqual([case["outcome"] for case in response["result"]["cases"]], [
            {"returned": None}, {"raised": "InvalidInput"}, {"exit": {"status": 2, "stdout": "usage"}},
            {"unsupported": "cyclic value"}, {"unavailable": "missing dependency"}])

    def test_ambiguous_or_lossy_requests_are_rejected(self):
        request = json.loads((ROOT / "protocol/request.json").read_bytes())
        for key, value in (("protocol_version", 3), ("protocol_version", True), ("protocol_version", 1.0), ("timeout_ms", 0)):
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                validate_request(dict(request, **{key: value}))
        for revision in ("main", "1234567", BASE + "\n"):
            with self.subTest(revision=revision), self.assertRaises(ProtocolError):
                validate_request(dict(request, params=dict(request["params"], revision=revision)))
        for cases in ([], [CASES[0], dict(CASES[1], id="count")], [{"id": "empty"}],
                      [{"id": "bad", "input": (1,)}], [{"id": "bad", "input": {1: "key"}}],
                      [{"id": "bad", "input": "x" * 262144}], [{"id": "bad", "input": float("nan")}]):
            with self.assertRaises(ProtocolError):
                validate_request(dict(request, params=dict(request["params"], cases=cases)))

    def test_proofs_must_reference_the_selected_finding_draft_and_revision(self):
        envelope = {"protocol_version": 1, "request_id": "check", "operation": "verify"}
        params = {"revision": HEAD, "expectation": choose("base"),
                  "draft": {"source": "check", "assertion_id": "count"}}
        request = dict(envelope, timeout_ms=500, params=params)
        proof = {"revision": HEAD, "evidence_id": "c" * 64, "assertion_id": "count",
                 "draft_sha256": hashlib.sha256(b"check").hexdigest(),
                 "status": "assertion_failed", "actual": {"returned": False}}
        validate_request(request)
        validate_response(request, dict(envelope, result=proof))
        with self.assertRaises(ProtocolError):
            validate_request(dict(request, params=dict(params, revision="d" * 40)))
        for change in ({"evidence_id": "d" * 64}, {"draft_sha256": "e" * 64}, {"assertion_id": "other"},
                       {"status": "fail"}, {"actual": {"unsupported": "unknown"}}):
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                validate_response(request, dict(envelope, result={**proof, **change}))

    def test_a_finding_requires_two_distinct_revisions_and_observations(self):
        for change in ({"revision": BASE}, {"observation": {"returned": 0}}):
            choice = choose("head")
            choice["finding"]["head"].update(change)
            with self.subTest(change=change), self.assertRaises(ProtocolError):
                validate_request({"protocol_version": 1, "request_id": "generation", "timeout_ms": 1000,
                                  "operation": "generate", "params": {"expectation": choice}})


if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.exit("Usage: test_adapter_contract.py COMMAND [ARG ...]")
    AdapterContract.command = sys.argv[1:]
    unittest.main(argv=sys.argv[:1], defaultTest="AdapterContract", verbosity=2)
