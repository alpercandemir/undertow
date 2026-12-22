# Write an Undertow adapter

An adapter runs cases for one kind of project. It is a program in any language that reads one request file and writes one response file. Only `execute` is required. Discovery, test generation and verification are optional. The [architecture](architecture.md#adapter-protocol) explains the design.

## Run the fixture

After the [test setup](../AGENTS.md#checks-from-the-repository-root), run this from the repository root.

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

Expect only `execute` and two ordered results, `0` for `count` and `False` for `enabled`. The [fixture](../protocol/fixture.py) also prints noise on stdout, which is ignored. See a [sample request](../protocol/request.json) and [response](../protocol/response.json).

## Run a comparison through the coordinator

The [coordinator](../src/undertow/coordinator.py) repeats and isolates cases for any adapter. Create the stock-feed repository from the [contributor example](../CONTRIBUTING.md#reproduce-a-python-review) first.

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

Leave out the plans to ask the adapter for suggestions. [Coordinator tests](../tests/test_coordinator.py) show the fixture reading different committed values and verifying a choice.

## Implement the process boundary

1. Accept two final arguments, the absolute request and response filenames. Read one UTF-8 JSON object from the first and write one to the second. Close the regular file and exit zero. Each call starts a new process without a shell. Use absolute script paths. The client supplies `PATH` and `LC_ALL=C.UTF-8`, closes stdin to input and discards stdout and stderr. Keep diagnostics in the response. Exclude secrets, private inputs and raw logs.
2. For project operations, the caller passes a freshly prepared working directory as `snapshot=`. Without it the client uses its temporary directory. Check that source, modules and build products came from the selected revision. Return unavailable if provenance cannot be established. The client checks the reported identity but cannot attest to what was loaded. Use only trusted revisions, adapters and reviewed scenarios. Temporary directories provide [no security sandbox](../SECURITY.md).
3. Validate against the [Draft 2020-12 schema](../protocol/v1.schema.json). A request has integer `protocol_version` 1, a fresh `request_id`, an `operation`, `timeout_ms` and `params`. Echo the first three fields exactly. Supply either `result` or `error`. An operation failure can return `"error": {"code": "unavailable", "reason": "missing dependency"}`. Other codes are `unsupported` and `invalid_request`. The client raises `ProtocolError` and releases no partial results.
4. Bound each file to 262144 bytes. Keep nesting at most 64 levels below the root. Use unique string keys, finite JSON numbers and valid UTF-8. Preserve nulls, booleans, numbers, strings, arrays and objects. Surface unsupported native values, cycles or precision loss explicitly. Never silently coerce a value to null or truncate it. The coordinator compares sorted JSON, preserving array order and distinguishing `0`, `0.0` and `false`.
5. Finish within the relative process budget in milliseconds, including startup. The default is 8000 per call. The client waits against a monotonic deadline and kills the process group on timeout. A crash, nonzero adapter exit, timeout, absent file or invalid frame invalidates the operation. An adapter should clean up its children even on success. Detached processes and external effects can persist.

The production workers check the complete request before running anything. A decimal must keep its value when converted to a float and back, so `0.10` is valid and `0.10000000000000001` is not.

## Implement the operations

| Operation | Request parameters | Successful result |
| --- | --- | --- |
| `capabilities` | `{}` | `{"operations":["execute"]}` for basic support. Include each optional operation you support once. |
| `execute` | Full `revision`, `scenario` with an ID and adapter-defined JSON object `definition`, and ordered `cases` with unique IDs and explicit `input`. | Same `revision`, `scenario_id` and one `{id, outcome}` per case in exactly that order. |
| `discover` | `revision` | Same `revision` and editable `suggestions`, each containing a scenario and cases. An empty array is valid. |
| `generate` | `expectation` containing the selected finding and `side` | Same `evidence_id` and a `draft` containing standalone `source` text and a stable `assertion_id`. |
| `verify` | One `revision` from that finding, the same `expectation` and the exact `draft` | One proof with `revision`, `evidence_id`, `assertion_id`, `draft_sha256` and `status`. Include `actual` only for an assertion failure. |

- **Identity.** Use full lowercase Git IDs of 40 or 64 hex characters and the same scenario definition on both sides. A missing, duplicate, extra or reordered case invalidates the whole response.
- **Outcomes.** Each has exactly one key. `returned` holds a JSON value, including null. `raised` holds the type of an application exception. `exit` holds a program's `status` with optional `stdout`, `stderr` and `json`. Use `unsupported` or `unavailable` with a reason for one case that cannot be compared, and an error frame when the whole batch fails.
- **Findings.** Only the coordinator confirms them. A reviewer chooses a side afterwards.
- **Verification.** Hash the exact UTF-8 draft with SHA-256. Report `pass` only for the intended test with clean setup and teardown. Report `assertion_failed` only for the generated assertion, with the observed value. Anything else is unavailable. [`verify_and_save`](../src/undertow/coordinator.py) then decides whether to save.

Unknown versions are rejected. Capabilities select optional operations within v1, and a new field or operation needs a new version. Protocol, configuration and report versions change independently.

## Existing adapters

Each worker takes the two protocol paths last. Run it with `python3 -IB`, an absolute path and a disposable copy of one revision as the working directory.

| Worker | Operations | Notes |
| --- | --- | --- |
| [Python](../src/undertow/python/worker.py) | All | Pass an absolute `--probe` and one `--module` per module. It checks the probe's hash. |
| [JavaScript and TypeScript](../src/undertow/javascript/worker.py) | All | Exceptions include the mode, as in `reject:TypeError`. Discovery needs `--base-tree`. |
| [Command](../src/undertow/command/worker.py) | `execute` | Build the scenario with `plan(load(path))` from [config.py](../src/undertow/command/config.py). |
| [HTTP](../src/undertow/http/worker.py) | `execute` | A case is a list of one to eight request steps. An incomplete sequence has no partial result. |

## Check compatibility

Run the [contract suite](../tests/test_adapter_contract.py) against your adapter by adding its command. The suite appends the two file paths and checks the operations it advertises.

```sh
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/protocol/fixture.py"
python3 -B tests/test_adapter_contract.py python3 -IB "$PWD/protocol/fixture.py" --full
```

Provide a small entry point that maps these cases to your runtime. The entry points for [Python](../tests/python_contract.py), [commands](../tests/command_contract.py), [HTTP](../tests/http_contract.py) and [JavaScript](../tests/javascript_contract.py) are examples.

- **`execute`.** The `echo` scenario has an empty definition. Return the input for `count` (0), `enabled` (false) and `empty` (null), and reject an unknown protocol version.
- **`discover`.** Suggest the ordered count and enabled cases for `echo`.
- **`generate` and `verify`.** The `stock` scenario reads `value.json` from the working directory, which holds 0 on base and false on head. The suite checks both choices. If you support only `verify`, accept a JSON observation as the draft and `count` as the assertion ID.

Test isolation, source identity and runner diagnostics separately, because the shared suite cannot see them.
