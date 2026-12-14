"""Execution-only command adapter for Undertow protocol v1."""

from pathlib import Path
import signal
import sys
import tempfile
import time

START = time.monotonic()

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from undertow.command.config import validate
from undertow.command.runtime import Unavailable, execute, prepare
from undertow.protocol import ProtocolError, encode, read_response, validate_request


def batch(params, deadline, adapter, execute_case):
    scenario = params["scenario"]
    definition = scenario["definition"]
    if definition.keys() & {"name", "cases", "repeats", "max_findings"}:
        raise ValueError("Unexpected scenario fields")
    validate({**definition, "name": scenario["id"],
              "cases": {case["id"]: case["input"] for case in params["cases"]}}, adapter=adapter)
    prepare(definition, deadline)
    cases = [{"id": case["id"], "outcome": execute_case(definition, case["input"], deadline)}
             for case in params["cases"]]
    return {"revision": params["revision"], "scenario_id": scenario["id"], "cases": cases}


def main(*, adapter="command", execute_case=execute, start=START):
    source, target = map(Path, sys.argv[1:])
    request = read_response(source)
    validate_request(request)
    response = {key: request[key] for key in ("protocol_version", "request_id", "operation")}
    params = request["params"]
    if request["operation"] == "capabilities":
        response["result"] = {"operations": ["execute"]}
    elif request["operation"] == "execute":
        try:
            # Reserve time to kill children, close files and return the frame.
            deadline = start + request["timeout_ms"] / 1000 - 0.25
            if source.parent.resolve().is_relative_to(Path.cwd()):
                raise Unavailable("supply a separate project snapshot")
            tempfile.tempdir = str(source.parent)
            response["result"] = batch(params, deadline, adapter, execute_case)
        except Unavailable as error:
            response["error"] = {"code": "unavailable", "reason": str(error)}
        except ValueError as error:
            response["error"] = {"code": "invalid_request", "reason": str(error)}
    else:
        response["error"] = {"code": "unsupported", "reason": "Only execute is available"}
    try:
        data = encode(response)
    except ProtocolError as error:
        response.pop("result", None)
        response["error"] = {"code": "unavailable", "reason": str(error)}
        data = encode(response)
    target.write_bytes(data)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
