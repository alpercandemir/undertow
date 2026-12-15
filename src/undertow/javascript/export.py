"""Generate one self-contained node:test file and interpret its runner evidence."""

import hashlib
import json
from pathlib import Path

from undertow.command.process import Unavailable, run
from undertow.domain import same_observation
from undertow.reports import invocation_id

TEST = "regression.test.mjs"
HERE = Path(__file__).parent


def literal(value):
    # Parse data rather than emitting object literals (__proto__ is a valid JSON key).
    return f"JSON.parse({json.dumps(json.dumps(value, separators=(',', ':')))})"


def runtime_target(target):
    if target["module"].endswith(".ts"):
        return dict(target, module=target["module"][:-3] + ".js")
    return target


def generate(expectation, *, adopt=False):
    finding, side = expectation["finding"], expectation["side"]
    if finding["evidence_id"] != invocation_id(finding):
        raise ValueError("The finding does not match its evidence ID")
    for evidence in (finding["base"], finding["head"]):
        value = evidence["observation"]
        if "returned" not in value:
            mode, _, name = value.get("raised", "").partition(":")
            if mode not in ("throw", "reject") or not name:
                raise ValueError("Expected a native return, throw or rejection observation")
    target = finding["scenario"]["definition"]["javascript"]
    identity = f"{finding['scenario']['id']}.{finding['case']['id']} {side} {finding['evidence_id']}"
    runtime = runtime_target(target)
    if adopt and target["module"].endswith(".ts"):
        runtime = dict(runtime, module="./dist/" + runtime["module"].removeprefix("./"))
    module = json.dumps(runtime, sort_keys=True)
    arguments = literal(finding["case"]["input"])
    source = f'''import test from "node:test";
import assert from "node:assert/strict";

// Base {finding["base"]["revision"]}
// Head {finding["head"]["revision"]}
test("{identity}", async () => {{
  const result = await observe({module}, {arguments}, true);
  if (result.unavailable || result.unsupported) throw Error(result.unavailable || result.unsupported);
  // Compare the same validated JSON values as replay, including null-prototype dictionaries.
  const observed = JSON.parse(JSON.stringify(result));
  const expected = {literal(finding[side]["observation"])};
  assert.deepStrictEqual(observed, expected);
}});

''' + (HERE / "values.mjs").read_text(encoding="utf-8")
    return {"evidence_id": finding["evidence_id"], "draft": {"assertion_id": identity, "source": source}}


def run_test(project, env, deadline, revision, expectation, draft, placement=None):
    from undertow.protocol import read_response
    from undertow.git import path_in_snapshot
    finding = expectation["finding"]
    data = draft["source"].encode("utf-8")
    if placement and (placement.is_absolute() or ".." in placement.parts):
        raise Unavailable("Invalid placement")
    test = path_in_snapshot(project, placement or Path(TEST))
    try:
        with test.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        raise Unavailable(f"{TEST} already exists in the project") from None
    result = project.parent / "events.json"
    command = ["node", "--test", f"--test-reporter={(HERE / 'reporter.mjs').as_uri()}",
               f"--test-reporter-destination={result}"]
    if placement:
        env["UNDERTOW_TEST_FILE"] = str(test.resolve())
    else:
        command.append(TEST)
    timeout = finding["scenario"]["definition"].get("timeout_ms", 2000)
    child = run(command, project, env, timeout, deadline)
    if test.is_symlink() or not test.is_file() or test.stat().st_size != len(data) or test.read_bytes() != data:
        raise Unavailable("The draft changed during verification")
    events = read_response(result)
    if "unavailable" in events:
        raise Unavailable(events["unavailable"])
    lines = draft["source"].splitlines()
    if (events.get("name") != draft["assertion_id"] or events.get("file") != str(test.resolve())
            or events.get("line") != lines.index(f'test("{draft["assertion_id"]}", async () => {{') + 1):
        raise Unavailable("Expected one generated test with clean setup and teardown")
    proof = {"revision": revision, "evidence_id": finding["evidence_id"], "assertion_id": draft["assertion_id"],
             "draft_sha256": hashlib.sha256(data).hexdigest(), "status": events["status"]}
    if events["status"] == "pass" and child.returncode == 0:
        return proof
    expected = finding[expectation["side"]]["observation"]
    if (events["status"] == "assertion_failed" and child.returncode == 1
            and events["assertionLine"] == lines.index("  assert.deepStrictEqual(observed, expected);") + 1
            and same_observation(events["expected"], expected)):
        return dict(proof, actual=events["actual"])
    raise Unavailable("Runner did not identify the generated assertion")
