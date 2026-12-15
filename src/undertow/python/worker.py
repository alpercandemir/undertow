"""Python adapter for Undertow protocol v1."""

import argparse
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from undertow.protocol import read_request
from undertow.python.discovery import discover
from undertow.python.export import generate
from undertow.python.runtime import execute
from undertow.python.verification import verify


def run(args, operation, params):
    if operation == "capabilities":
        operations = ["execute", "discover"]
        if args.probe:
            operations.extend(["generate", "verify"])
        return {"operations": operations}
    if operation == "discover":
        plans = discover(args.probe, args.module, args.base_tree, args.changes)
        return {"revision": params["revision"], "suggestions": plans}
    if operation == "execute":
        definition = params["scenario"]["definition"]
        if args.probe and (not args.module or definition.get("modules") != args.module):
            raise ValueError("The declared probe modules do not match the scenario.")
        cases = execute(params["scenario"], params["cases"], args.probe, args.request.parent)
        return {"revision": params["revision"], "scenario_id": params["scenario"]["id"], "cases": cases}
    if operation == "generate":
        return generate(args.probe, params["expectation"], adopt=args.adopt)
    if operation == "verify":
        definition = params["expectation"]["finding"]["scenario"]["definition"]
        if not args.module or definition.get("modules") != args.module:
            raise ValueError("The declared probe modules do not match the scenario.")
        return verify(args, **params)
    raise ValueError("Unsupported operation.")


def main(handler=run):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adopt", action="store_true")
    parser.add_argument("--placement", type=Path)
    parser.add_argument("--logs", type=Path)
    parser.add_argument("--probe", type=Path)
    parser.add_argument("--module", action="append", default=[])
    parser.add_argument("--base-tree", type=Path)
    parser.add_argument("--changes", type=Path)
    parser.add_argument("request", type=Path)
    parser.add_argument("response", type=Path)
    args = parser.parse_args()
    sys.argv[1:] = []
    request = read_request(args.request)
    response = {key: request[key] for key in ("protocol_version", "request_id", "operation")}
    try:
        response["result"] = handler(args, request["operation"], request["params"])
    except (ValueError, SyntaxError) as error:
        if request["operation"] == "verify":
            print(error, file=sys.stderr)
        response["error"] = {"code": "unavailable", "reason": str(error)}
    except OSError:
        response["error"] = {"code": "unavailable", "reason": "could not read the probe or snapshot"}
    # Preserve discovery input order and the historical ordering of observed objects.
    data = json.dumps(response, sort_keys=request["operation"] == "execute",
                      ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    args.response.write_text(data, encoding="utf-8")


if __name__ == "__main__":
    main()
