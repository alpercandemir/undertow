"""Undertow v1 bridge for isolated Node processes."""

import argparse
import os
from pathlib import Path
import shutil
import signal
import sys
import tempfile
import time

START = time.monotonic()

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from undertow.command.config import plan, validate
from undertow.command.process import Unavailable, run
from undertow.command.runtime import environment
from undertow.javascript.export import generate, run_test, runtime_target
from undertow.protocol import ProtocolError, encode, read_request, read_response
from undertow.javascript.runtime import check_node


def excluded(directory, names):
    root = Path(directory)
    return {name for name in names if (root / name).is_symlink()
            or name.lower() in {"node_modules", "dist", "build", "out"}
            or (name.endswith(".js") and (root / name).with_suffix(".ts").exists())}


def case_tree(tree, root):
    project = shutil.copytree(tree, root / "project", symlinks=True, ignore=excluded)
    if runtime := os.environ.get("UNDERTOW_RUNTIME"):
        # Only the prepared copy can satisfy package imports in this case.
        shutil.copytree(Path(runtime) / "node_modules", project / "node_modules")
    return project


def invoke(tree, target, arguments, timeout, deadline):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        project = case_tree(tree, root)
        source, result = root / "call.json", root / "outcome.json"
        source.write_bytes(encode({"target": target, "args": arguments}))
        try:
            child = run(["node", Path(__file__).with_name("invoke.mjs"), source, result],
                        project, environment(root, {}), timeout, deadline)
            if child.returncode or not result.is_file():
                raise Unavailable("Node worker failed")
            return read_response(result)
        except (Unavailable, ProtocolError) as error:
            return {"unavailable": str(error)}


def build(root, deadline):
    output = root / "build"
    output.mkdir()
    child = run(["node", Path(__file__).with_name("build.mjs"), output],
                Path.cwd(), environment(root, {}), 8000, deadline)
    if child.returncode:
        raise Unavailable("TypeScript build failed. Check syntax and install pinned TypeScript 5.9.3")
    return output


def validate_cases(scenario, cases):
    definition = scenario["definition"]
    if definition.keys() & {"name", "cases", "repeats", "max_findings"}:
        raise ValueError("Unexpected scenario fields")
    validate({**definition, "name": scenario["id"],
              "cases": {case["id"]: case["input"] for case in cases}}, adapter="javascript")


def execute(params, deadline):
    scenario = params["scenario"]
    validate_cases(scenario, params["cases"])
    definition = scenario["definition"]
    check_node(deadline)
    target = definition["javascript"]
    with tempfile.TemporaryDirectory() as directory:
        tree = Path.cwd()
        if target["module"].endswith(".ts"):
            tree = build(Path(directory), deadline)
            target = runtime_target(target)
        timeout = definition.get("timeout_ms", 2000)
        cases = []
        for case in params["cases"]:
            if time.monotonic() >= deadline:
                outcome = {"unavailable": "adapter timeout before launch"}
            else:
                outcome = invoke(tree, target, case["input"], timeout, deadline)
            cases.append({"id": case["id"], "outcome": outcome})
    return {"revision": params["revision"], "scenario_id": scenario["id"], "cases": cases}


def verify(deadline, revision, expectation, draft, *, adopt=False, placement=None):
    finding = expectation["finding"]
    validate_cases(finding["scenario"], [finding["case"]])
    if draft != generate(expectation, adopt=adopt)["draft"]:
        raise ValueError("Draft differs from the selected generated test")
    check_node(deadline)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        tree = Path.cwd()
        typescript = finding["scenario"]["definition"]["javascript"]["module"].endswith(".ts")
        runtime = root / "runtime"
        runtime.mkdir()
        env = environment(runtime, {})
        if placement:
            # Exercise default discovery from the actual project root. Never
            # let tracked build products satisfy a missing TypeScript import.
            project = tree
            if not adopt or (project / "node_modules").exists():
                raise Unavailable("Expected a clean project")
            shutil.copytree(Path(os.environ["UNDERTOW_RUNTIME"]) / "node_modules", project / "node_modules")
            if typescript:
                compiler = Path(__file__).parent / "node_modules/typescript/bin/tsc"
                if (project / "dist").exists() or not (project / "tsconfig.json").is_file():
                    raise Unavailable("A clean project build is required")
                child = run(["node", compiler, "--project", "tsconfig.json"], project, env, 10000, deadline)
                if child.returncode:
                    raise Unavailable("Project TypeScript build failed")
        elif typescript and adopt:
            project = root / "project"
            project.mkdir()
            build(root, deadline).rename(project / "dist")
            shutil.copytree(Path(os.environ["UNDERTOW_RUNTIME"]) / "node_modules", project / "node_modules")
        else:
            project = case_tree(build(root, deadline) if typescript else tree, root)
        return run_test(project, env, deadline, revision, expectation, draft, placement)


def discover(args, revision, deadline):
    if not args.base_tree:
        raise Unavailable("discovery requires --base-tree")
    check_node(deadline)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        output = root / "exports.json"
        child = run(["node", Path(__file__).with_name("discover.mjs"), args.base_tree, output],
                    Path.cwd(), environment(root, {}), 8000, deadline)
        if child.returncode:
            raise Unavailable("discovery failed. Check snapshots and install pinned TypeScript 5.9.3")
        exports = read_response(output)
    suggestions, notes = [], exports["notes"]
    for item in exports["suggestions"]:
        cases = {"count": [0], "enabled": [False]} if item.pop("arity") else {"omitted": []}
        config = {"version": 1, "name": item["export"], "javascript": item, "cases": cases}
        try:
            validate(config, adapter="javascript")
        except ValueError:
            notes.append(f"{item['module']}: unsupported module path or export name")
            continue
        suggestions.append(plan(config))
        if len(suggestions) == 6:
            notes.append("Reached six suggestions")
            break
    if args.diagnostics:
        args.diagnostics.write_bytes(encode(notes))
    return {"revision": revision, "suggestions": suggestions}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-tree", type=Path)
    parser.add_argument("--adopt", action="store_true")
    parser.add_argument("--placement", type=Path)
    parser.add_argument("--diagnostics", type=Path)
    parser.add_argument("request", type=Path)
    parser.add_argument("response", type=Path)
    args = parser.parse_args()
    source, target = args.request, args.response
    request = read_request(source)
    response = {key: request[key] for key in ("protocol_version", "request_id", "operation")}
    try:
        if request["operation"] == "capabilities":
            response["result"] = {"operations": ["execute", "discover", "generate", "verify"]}
        elif request["operation"] == "generate":
            choice = request["params"]["expectation"]
            finding = choice["finding"]
            validate_cases(finding["scenario"], [finding["case"]])
            response["result"] = generate(choice, adopt=args.adopt)
        elif request["operation"] in ("execute", "discover", "verify"):
            if source.parent.resolve().is_relative_to(Path.cwd()):
                raise Unavailable("supply a separate snapshot")
            tempfile.tempdir = str(source.parent)
            deadline = START + request["timeout_ms"] / 1000 - 0.25
            if request["operation"] == "discover":
                response["result"] = discover(args, request["params"]["revision"], deadline)
            elif request["operation"] == "verify":
                response["result"] = verify(deadline, **request["params"], adopt=args.adopt, placement=args.placement)
            else:
                response["result"] = execute(request["params"], deadline)
        else:
            response["error"] = {"code": "unsupported", "reason": "operation unavailable"}
        data = encode(response)
    except (Unavailable, ValueError, OSError) as error:
        response.pop("result", None)
        invalid = isinstance(error, ValueError) and not isinstance(error, ProtocolError)
        response["error"] = {
            "code": "invalid_request" if invalid else "unavailable",
            "reason": "snapshot unavailable" if isinstance(error, OSError) else str(error),
        }
        data = encode(response)
    target.write_bytes(data)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
