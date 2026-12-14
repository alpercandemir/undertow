"""Supply the v1 echo fixture as a changed native ESM function and stock as a JSON reader."""

import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from undertow.javascript import worker
from undertow.reports import invocation_id
from undertow.protocol import read_response, validate_request


def main():
    source, target = map(Path, sys.argv[-2:])
    request = read_response(source)
    validate_request(request)
    operation = request["operation"]
    if operation in ("generate", "verify"):
        # Translate the synthetic ID along with the definition. Production
        # generation and verification both require the canonical native ID.
        finding = request["params"]["expectation"]["finding"]
        original = finding["evidence_id"]
        finding["scenario"]["definition"] = {
            "version": 1, "javascript": {"module": "./stock.mjs", "export": "stock"}}
        finding["case"]["input"] = [finding["case"]["input"]]
        finding["evidence_id"] = invocation_id(finding)
        if operation == "verify":
            Path("stock.mjs").write_text('import {readFileSync} from "node:fs";\n'
                                         'export function stock() {return JSON.parse(readFileSync("value.json"));}')
        source.write_text(json.dumps(request))
        worker.main()
        response = read_response(target)
        if "result" in response:
            if response["result"]["evidence_id"] != finding["evidence_id"]:
                sys.exit("wrong evidence ID")
            response["result"]["evidence_id"] = original
            target.write_text(json.dumps(response))
        return
    if operation == "capabilities":
        return worker.main()

    base, head = source.parent / "base", source.parent / "head"
    base.mkdir()
    head.mkdir()
    (base / "echo.mjs").write_text("export function echo(value) { return null; }")
    (head / "echo.mjs").write_text("export function echo(value) { return value; }")
    os.chdir(head)
    sys.argv[1:1] = ["--base-tree", str(base)]
    definition = {"version": 1, "javascript": {"module": "./echo.mjs", "export": "echo"}}
    if operation == "execute":
        request["params"]["scenario"]["definition"] = definition
        for case in request["params"]["cases"]:
            case["input"] = [case["input"]]
        source.write_text(json.dumps(request))
    worker.main()
    if operation == "discover":
        response = read_response(target)
        suggestion, = response["result"]["suggestions"]
        if suggestion["scenario"]["definition"] != definition:
            sys.exit("wrong discovery target")
        suggestion["scenario"]["definition"] = {}
        for case in suggestion["cases"]:
            case["input"], = case["input"]
        target.write_text(json.dumps(response))


if __name__ == "__main__":
    main()
