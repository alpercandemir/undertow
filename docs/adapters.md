# Write an Undertow adapter

A basic adapter lists its capabilities and executes explicit cases. Discovery, test generation and verification are independent options. The [coordinator client](../src/undertow/protocol.py) and [shared values](../src/undertow/domain.py) are available from this checkout. The [Python replay commands](behavior-replay.md) use this protocol through the [coordinator](../src/undertow/coordinator.py).

The [installed CLI](installation.md) ships the same schema and workers. Installed Python scenarios identify an editable probe and declared modules. The worker plans the inputs from the probe. Other configured scenarios use explicit ordered cases. Saved review selection uses a [separate receipt](adr/0009-installed-review.md) and requires no additional v1 operations.

## Run the fixture

From the repository root, follow the [test setup](../AGENTS.md#checks-from-the-repository-root). The coordinator uses Python 3.11+ and `jsonschema==4.25.1`. An adapter can use any runtime.

```sh
PYTHONPATH=src python3 -B - <<'PY'
from pathlib import Path
import sys
from undertow.protocol import Adapter

adapter = Adapter([sys.executable, "-IB", str(Path("protocol/fixture.py").resolve())])
print(adapter.operations)
print(adapter.call("execute", revision="a" * 40,
                   scenario={"id": "echo", "definition": {}},
                   cases=[{"id": "count", "input": 0}, {"id": "enabled", "input": False}]))
PY
```

Expect only `execute` and two ordered results, numeric zero for `count` and boolean false for `enabled`. The [fixture](../protocol/fixture.py) prints application noise on stdout. Only its response file supplies evidence. The [sample request](../protocol/request.json) and [sample response](../protocol/response.json) illustrate five other outcomes for a hypothetical scenario. The suite validates this pair separately.

## Run a comparison through the coordinator

After the [contributor example](../CONTRIBUTING.md#reference-commands-for-the-python-migration) creates the stock-feed repository, run this from the Undertow root. This uses the execution-only fixture and the real Git snapshots. Its echo case stays unchanged.

```sh
PYTHONPATH=src python3 -B - "$repo" <<'PYTHON'
from pathlib import Path
import sys
from undertow.coordinator import replay
from undertow.git import revisions, snapshots
from undertow.protocol import Adapter

repo = Path(sys.argv[1])
base, head = revisions(repo, "HEAD^", "HEAD")
adapter = Adapter([sys.executable, "-IB", Path("protocol/fixture.py").resolve()])
plan = {"scenario": {"id": "echo", "definition": {}},
        "cases": [{"id": "count", "input": 0}, {"id": "enabled", "input": False}]}
with snapshots(repo, base, head) as trees:
    result = replay(adapter, trees, [plan], limit=1)
print(result.status, [entry["disposition"] for entry in result.comparisons])
PYTHON
```

Pass ordered plans with the shape of v1 discovery suggestions. Omit the plans to request discovery on a fresh head tree if the adapter advertises it. The coordinator returns ordered `comparisons`, confirmed `findings`, `notes` and `status`. [Coordinator tests](../tests/test_coordinator.py) show the fixture reading different committed values and the full fixture verifying a choice. Use `adapter.operations` to check optional operations before offering them.

The [Python worker](../src/undertow/python/worker.py) accepts an absolute `--probe` path and repeated `--module` names before the two protocol paths. It checks the probe digest on execution and generation. Direct discovery uses a pristine base tree and a file of NUL-separated modified paths supplied at launch. Only probe mode offers generation and verification. Each verification process can write a separate local pytest log. The proof travels in the response file.

## Run the local HTTP adapter

Use the [HTTP checkout](http-replay.md) or launch the [worker](../src/undertow/http/worker.py) with isolated Python and an absolute script path. It advertises only `execute`. Pass a disposable snapshot. Use `plan(load(path, adapter="http"))` from [configuration](../src/undertow/command/config.py). The scenario definition contains version 1, `http` and optional preparation and per-request timeout. A case input is an array of one to eight request steps.

The worker starts a fresh service with an [inherited socket](adr/0008-local-http-listener.md) for each case. A successful outcome has the form `{"returned":[{"status":201,"json":{"discount":0}}]}`. Header keys use lowercase and values use arrays. An incomplete sequence yields `unavailable` without any partial return. Preparation failures invalidate the batch. The [checkout report](http-replay.md#service-lifetime-and-evidence) replaces request and startup details with hashes. Raw protocol files have the full inputs and are temporary.

## Run the native Node adapter

Use the [native setup](../CONTRIBUTING.md#native-javascript-and-typescript) and [supported layouts](javascript-replay.md#supported-projects). The [v1 bridge](../src/undertow/javascript/worker.py) advertises `execute`, `discover`, `generate` and `verify`. Launch it with `python3 -IB` and an absolute script path. As for command replay, supply a separate disposable snapshot.

For execution, read `load(path, adapter="javascript")` from [configuration](../src/undertow/command/config.py) and pass `plan(config)` to the coordinator. The scenario definition carries version 1, `javascript` with `module` and `export`, and an optional per-case timeout. A case input is the list of positional arguments. Synchronous and fulfilled values use `returned`. The exception tag includes the mode, for example `{"raised":"reject:TypeError"}`. [Native report v1](javascript-replay.md#read-the-evidence) retains the definition and both revision-tagged observations for each finding.

For discovery pass `--base-tree` with an absolute pristine base directory before the two protocol files and use a fresh head tree as the working directory. The pinned parser compares sources on disk. V1 carries suggestions only. The checkout supplies `--diagnostics` with a separate temporary filename for skip notes and publishes them in `discovery.json`. Review the generated cases before replay. Empty suggestions provide no evidence of unchanged behavior.

For [native test export](javascript-replay.md#keep-one-behavior), build an expectation from one confirmed finding and a reviewer-selected side. Use the full canonical evidence ID. The worker validates the scenario and positional input, checks the ID and produces a deterministic ES module with an assertion ID specific to that finding and choice. Generation does not load the target. To verify, pass the unchanged draft, expectation and one recorded revision with its own disposable tree. The worker checks the regenerated bytes, rebuilds TypeScript if needed and invokes the [selected runner](adr/0007-native-test-runner.md). Keep the save decision in the coordinator.

```python
# Given the native adapter, a selected finding and freshly extracted trees
from undertow.coordinator import verify_and_save

choice = {"finding": finding, "side": "base"}
draft = adapter.call("generate", expectation=choice)["draft"]
record = verify_and_save(adapter, trees, choice, draft, output / "regression.test.mjs", include_proofs=True)
```

Use a fresh output directory. The native checkout includes each proof or unavailable reason in `verification.json`. A valid single-side assertion failure still needs the exact opposite observation and the other side's pass. Inspect `verified` before using an export.

## Implement the process boundary

1. Accept two final arguments, the absolute request and response filenames. Read one UTF-8 JSON object from the first and write one to the second. Close the regular file and exit zero. Each call starts a new process without a shell. Use absolute script paths. The client supplies `PATH` and `LC_ALL=C.UTF-8`, closes stdin to input and discards stdout and stderr. Keep diagnostics in the response. Exclude secrets, private inputs and raw logs.
2. For project operations, the caller passes a freshly prepared working directory as `snapshot=`. Without it the client uses its temporary directory. Check that source, modules and build products came from the selected revision. Return unavailable if provenance cannot be established. The client checks the reported identity but cannot attest to what was loaded. Use only trusted revisions, adapters and reviewed scenarios. Temporary directories provide [no security sandbox](../SECURITY.md).
3. Validate against the [Draft 2020-12 schema](../protocol/v1.schema.json). A request has integer `protocol_version` 1, a fresh `request_id`, an `operation`, `timeout_ms` and `params`. Echo the first three fields exactly. Supply either `result` or `error`. An operation failure can return `"error": {"code": "unavailable", "reason": "missing dependency"}`. Other codes are `unsupported` and `invalid_request`. The client raises `ProtocolError` and releases no partial results.
4. Bound each file to 262144 bytes. Keep nesting at most 64 levels below the root. Use unique string keys, finite JSON numbers and valid UTF-8. Preserve nulls, booleans, numbers, strings, arrays and objects. Surface unsupported native values, cycles or precision loss explicitly. Never silently coerce a value to null or truncate it. The coordinator compares sorted JSON, preserving array order and distinguishing `0`, `0.0` and `false`.
5. Finish within the relative process budget in milliseconds, including startup. The default is 8000 per call. The client waits against a monotonic deadline and kills the process group on timeout. A crash, nonzero adapter exit, timeout, absent file or invalid frame invalidates the operation. An adapter should clean up its children even on success. Detached processes and external effects can persist.

The four production workers check the complete request before dispatch. Malformed frames fail the process without a success response. Decimal and exponent tokens must retain their decimal value after conversion to a float and back through JSON. For example, `0.10` and `5e-324` survive, while `0.10000000000000001` and `1e-500` invalidate the frame. This check applies to inputs, observations and verification proofs.

## Implement the operations

| Operation | Request parameters | Successful result |
| --- | --- | --- |
| `capabilities` | `{}` | `{"operations":["execute"]}` for basic support. Include each optional operation you support once. |
| `execute` | Full `revision`, `scenario` with an ID and adapter-defined JSON object `definition`, and ordered `cases` with unique IDs and explicit `input`. | Same `revision`, `scenario_id` and one `{id, outcome}` per case in exactly that order. |
| `discover` | `revision` | Same `revision` and editable `suggestions`, each containing a scenario and cases. An empty array is valid. |
| `generate` | `expectation` containing the selected finding and `side` | Same `evidence_id` and a `draft` containing standalone `source` text and a stable `assertion_id`. |
| `verify` | One `revision` from that finding, the same `expectation` and the exact `draft` | One proof with `revision`, `evidence_id`, `assertion_id`, `draft_sha256` and `status`. Include `actual` only for an assertion failure. |

Use full lowercase Git object IDs of 40 or 64 hex characters. Use the same scenario definition on both sides, including the identity of reviewed probe bytes where applicable. Preserve case IDs during isolated reruns. Missing, duplicate, additional or reordered cases invalidate the entire response.

Each outcome has exactly one key. Use `returned` for a JSON value including null, `raised` for the application exception type, or `exit` for a program's integer `status` with optional `stdout`, `stderr` and structured `json`. A program's status 2 can be an observation even though an adapter's exit 2 is a failure. For a single noncomparable case use `unsupported` or `unavailable` with a nonblank reason. Use a frame error for failures affecting the whole batch.

The coordinator owns repeat checks and single-case confirmation. An adapter cannot declare a finding. A reviewer chooses base or head only after confirmation. To verify, hash the draft's exact UTF-8 source with SHA-256 and report lowercase hex. Report `pass` only after the intended test passes with clean setup and teardown. Report `assertion_failed` only for the generated assertion and include the observed value as a tagged observation. Treat unrelated failures, skips and setup problems as unavailable. The coordinator's `verified` check requires matching proofs, a pass on the chosen side and the recorded actual observation at that assertion on the other. Generation alone supplies no verification.

## Relate the values to current evidence

| Shared value | [Behavior report v2](behavior-replay.md#behavior-report-schema) and local verification |
| --- | --- |
| Revision | `base.sha` and `head.sha` in comparison order. Snapshot directories are transient. |
| Scenario | Target plus probe digest, declared modules and adapter input type where applicable. |
| Case | Named `case` or a stable ID derived from target and original index. The finding retains the input. Numeric probe strings stay adapter-defined. |
| Observation | A finding's `base` or `head` return or exception. Command reports retain the [exit observation](command-replay.md#read-the-evidence) in a separate format. |
| Comparison | Ordered case record with disposition, reason and optional evidence link. The report aggregates coverage and status. |
| Finding | The linked `evidence_id`, scenario, case and two observations paired with the exact report revisions. Preserve the [existing ID algorithm](behavior-replay.md#behavior-report-schema). |
| Expectation | The selected finding and `expect` side in `verification.json`. Skipping creates no expectation. |
| Verification | The selected ID, SHAs, two side outcomes and `verified` decision. Python retains a summary. Native export also retains both proofs or rejection reasons. |

## Check compatibility

V1 uses closed envelopes. Reject unknown versions before execution. A field or operation outside the schema requires a separately agreed protocol version. Capabilities select optional operations within v1. The client rejects unadvertised operations before launch. Protocol, configuration and report versions change independently. Historical reports remain readable through their existing readers. See [ADR 0006](adr/0006-adapter-frames.md).

Run the [contract suite](../tests/test_adapter_contract.py) for Sessions 06–10. Standard unittest discovery also runs it.

```sh
python3 -B -m unittest discover -s tests -p 'test_adapter_contract.py' -v
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/protocol/fixture.py"
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/protocol/fixture.py" --full
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/python_contract.py"
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/command_contract.py"
```

The [Python contract entry point](../tests/python_contract.py) supplies the synthetic project and maps the shared scenario names to Python probes. The production worker handles execution, draft generation and actual pytest verification. The [checkout tests](../tests/test_python_adapter.py) also exercise real package imports and command paths.

The [command contract entry point](../tests/command_contract.py) supplies an echo script and converts its successful JSON exit into the shared fixture’s return shape. Install PyYAML 6.0.3 for this integration. The [direct worker tests](../tests/test_command_adapter.py) check actual exit observations. Launch `src/undertow/command/worker.py` with isolated Python and a separate disposable snapshot. Use [config.plan](../src/undertow/command/config.py) on validated settings. The scenario ID is the configured name. The definition carries version, command and any preparation, environment, timeout and comparison settings. Cases travel in order outside the definition. The coordinator owns repeats and finding limits.

The [HTTP contract entry point](../tests/http_contract.py) starts a real loopback echo service through the production worker. It converts each scalar to a JSON POST and checks status 200 before unwrapping the JSON body. The [service tests](../tests/test_http_adapter.py) inspect the ordered v1 observations and cleanup directly.

```sh
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/http_contract.py"
```

After installing the native adapter dependencies, run its [contract entry point](../tests/javascript_contract.py). It supplies a modified ESM echo function, wraps each scalar as one positional argument and translates the discovered plan back to the fixture shape. For the stock contract it supplies a real JSON reader and maps the synthetic evidence ID to the canonical native finding and back. Both choices run the production generator and node:test verifier.

```sh
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/tests/javascript_contract.py"
```

Replace everything after `tests/test_adapter_contract.py` with your trusted adapter command and its arguments. The runner appends the two file paths and checks advertised capabilities. Supply a test entry point or fixture project for these cases.

- Execute `echo` with an empty definition. Return the input for `count` (0), `enabled` (false) and `empty` (null). Reject the test's unknown protocol version.
- If discovery is advertised, suggest the ordered count and enabled cases for echo.
- For generation and verification, the `stock` scenario reads `value.json` from the working directory. The runner supplies synthetic SHA values, one selected case and snapshots containing 0 on base and false on head. It checks both choices. A verification-only fixture accepts a JSON observation as the draft and `count` as the assertion ID.

The full fixture interprets a small JSON assertion. It demonstrates the messages and performs no native test export. Add runtime-specific tests for actual provenance, isolation, runner diagnostics and standalone tests alongside the shared checks.
