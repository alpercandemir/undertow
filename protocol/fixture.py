"""Tiny executable v1 adapter for contract tests."""

import hashlib
import json
from pathlib import Path
import sys


def observe(scenario, case):
    if scenario == {"id": "echo", "definition": {}}:
        return {"returned": case["input"]}
    if scenario == {"id": "stock", "definition": {"file": "value.json"}}:
        return {"returned": json.loads(Path("value.json").read_bytes())}
    return {"unsupported": "unknown fixture scenario"}


def run(operation, params):
    if operation == "capabilities":
        return {"operations": ["execute", "discover", "generate", "verify"] if "--full" in sys.argv else ["execute"]}
    if "--full" in sys.argv and operation == "discover":
        return {"revision": params["revision"], "suggestions": [{
            "scenario": {"id": "echo", "definition": {}},
            "cases": [{"id": "count", "input": 0}, {"id": "enabled", "input": False}],
        }]}
    if "--full" in sys.argv and operation == "generate":
        choice = params["expectation"]
        finding = choice["finding"]
        expected = finding[choice["side"]]["observation"]
        return {"evidence_id": finding["evidence_id"],
                "draft": {"assertion_id": finding["case"]["id"], "source": json.dumps(expected)}}
    if "--full" in sys.argv and operation == "verify":
        draft = params["draft"]
        finding = params["expectation"]["finding"]
        actual = observe(finding["scenario"], finding["case"])
        proof = {
            "revision": params["revision"], "evidence_id": params["expectation"]["finding"]["evidence_id"],
            "draft_sha256": hashlib.sha256(draft["source"].encode("utf-8")).hexdigest(),
            "assertion_id": draft["assertion_id"], "status": "pass",
        }
        if json.dumps(actual, sort_keys=True) != json.dumps(json.loads(draft["source"]), sort_keys=True):
            proof.update(status="assertion_failed", actual=actual)
        return proof
    if operation == "execute":
        print("application output")
        return {
            "revision": params["revision"], "scenario_id": params["scenario"]["id"],
            "cases": [{"id": case["id"], "outcome": observe(params["scenario"], case)}
                      for case in params["cases"]],
        }


def main():
    source, target = map(Path, sys.argv[-2:])
    request = json.loads(source.read_bytes())
    if type(request.get("protocol_version")) is not int or request["protocol_version"] != 1:
        sys.exit("unsupported protocol version")
    response = {key: request[key] for key in ("protocol_version", "request_id", "operation")}
    try:
        result = run(request["operation"], request["params"])
    except (OSError, ValueError):
        response["error"] = {"code": "unavailable", "reason": "cannot read value.json or draft"}
    else:
        if result is None:
            response["error"] = {"code": "unsupported", "reason": "operation not implemented"}
        else:
            response["result"] = result
    target.write_text(json.dumps(response), encoding="utf-8")


if __name__ == "__main__":
    main()
