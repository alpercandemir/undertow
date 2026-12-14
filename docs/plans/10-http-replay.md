# Session 10 · Local HTTP scenarios

**Requires 07.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Core](../adr/0001-language-independent-core.md) · [Configuration](../adr/0003-project-configuration.md) · [Command execution](07-command-replay.md) · [Security guidance](../../SECURITY.md)

Compare two local services through their observable HTTP behavior. This session depends on 07 and can proceed independently of 08–09. Reuse process preparation, deadlines, structured comparisons and cleanup.

## First failing example

Launch a small local order service per revision with separate fixture storage. Send the same order to both. Preserve status 201, change a discount from zero to null and vary a request ID. Ignoring only the request ID must leave the discount finding visible. Confirm the case again with clean state.

## Work in order

1. Extend configuration and schema for startup, readiness, local endpoint, method, request fixture, named response fields, comparison rules and time limits. Document defaults and review what can appear in evidence.
2. Start each service from its own prepared snapshot. Allocate separate loopback ports and disposable state. Check readiness with a deadline. Clean up processes and storage after success, failure or interruption.
3. Compare status, configured headers, text or structured bodies. Handle header case, malformed responses and timeouts deliberately. Apply narrow ignore rules before repeat checks. Report which rules applied.
4. Exercise a short ordered sequence such as create then read. Reset fixtures between repeats and confirm the whole sequence as one case. Reject unintended external destinations and redirects. Document any limits on controlling the child service's own network access.
5. Ship a runnable local example and troubleshooting guide. Defer production targets, shared databases and general infrastructure provisioning.

## Acceptance

- [x] The order example detects zero versus null and ignores the selected ID only. A response differing solely by the ID compares unchanged. Status-only and header-only changes are covered.
- [x] A delayed startup, port failure and invalid response have distinct diagnostics. No leftover child process, listener or fixture data affects another run.
- [x] The ordered sequence repeats independently. The fixtures need no external service or secrets. Restricted destinations cannot be reached by the replay client through a redirect.
- [x] Schema, capability report and example agree on the supported operations.

Run common, contract and local service checks. Record startup, cleanup and reproducibility evidence for 11.

## Handoff

2026-12-14 · Started at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f` with 35 modified and 77 untracked files from 01–09. Saved the starting paths and reviewed 07 and 09, including the coordinator, v1 client, configuration, process helpers, native export, fixtures and tests. Overlap includes the existing schema, command package, protocol client, guides and roadmap. Scope is execution and evidence for local HTTP only.

2026-12-14 · **Local review range.** The diff from `e5d4f74` also contains 01–09. Compared all 112 starting paths against the saved start. 97 stayed byte-identical. Reviewed the overlapping [schema](../../schema/undertow-v1.schema.json), [command helpers](../../src/undertow/command/), [client cancellation](../../src/undertow/protocol.py), CI, README, CONTRIBUTING, adapter, architecture, command and JavaScript guides and roadmap. New work includes the [checkout](../../actions/behavior-replay/http_replay.py), [HTTP package](../../src/undertow/http/), [order fixture](../../examples/http-replay/), `tests/{http_contract,test_http_*}.py`, [guide](../http-replay.md), SECURITY update and [ADR 0008](../adr/0008-local-http-listener.md). Coordinator, v1 wire schema, historical results and frozen inputs stayed unchanged.

### Order and lifecycle evidence

The first checkout test exited 2 without the command. The new entry point first rejected `http` in the schema, then lacked a worker. Ran the [guide commands](../http-replay.md#try-the-example) from the checkout and a clean public export. Both used `python3 -IB actions/behavior-replay/http_replay.py --repo "$repo" --against 'HEAD^' --head HEAD --output "$demo/create"` and started `python3 ./orders.py`. The configuration selected GET /ready, POST /orders and then an optional GET /orders/1. The two commits were `8c174cc83e1aa905b57d01ab60c4984c40ea155c` and `4f39fc28ae07ac4f2d32962a803b6c55cf365ccb`.

| One case per review | Base | Head | Evidence ID |
| --- | --- | --- | --- |
| Create, ignore only request_id | 201, discount 0 | 201, discount null | `95e2439cec51e415562262a3907546ae3a7d7e9ba4f4c375350ea2f5f6a1be4b` |
| Create then read | 201 then 200, both 0 | 201 then 200, both null | `d0149957529ba362bc17a60fd49b01c5b78f163e5d286f57dd0f3bb5cb0d0bcf` |

- Repeated sequence reports matched byte for byte. [Checkout checks](../../tests/test_http_replay.py) recorded six distinct ports, project roots and empty stores in base, base, head, head, base, head order. Each side read its own prepared product. Confirmation repeated both steps. The ID-only control matched. A 404 to 500 change, header-only change, missing to null and 0 to false each reproduced. Random IDs without filtering were unstable. A difference dependent on external state failed confirmation.
- [Service checks](../../tests/test_http_adapter.py) retried a delayed 503 to 200 startup. Early exit, readiness timeout, injected allocation and bind errors, preparation failure and malformed HTTP had distinct reasons. Interrupting the checkout initially left a process alive. SIGINT, normal completion, invalid responses and slow continuous data now leave no live service, helper, reachable listener or case storage in these checks. Failure on step two discards step one.
- [Schema checks](../../tests/test_http_config.py) reject unsafe destinations, broad filters and credential headers. Invalid settings initially leaked a supplied value. Diagnostics now report positions and rules. Proxy and redirect listeners received no connections. The worker advertises only execute. No export or verification file was written.

### Regression checks

Used macOS 27.2.1 arm64, Git 2.54.0, Apple Clang 21.0.0, Python 3.12.13, pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, npm 11.19.1 and locked TypeScript 5.9.3. Also ran the HTTP suite with Python 3.14.7.

- [Contributor checks](../../CONTRIBUTING.md) passed for focused behavior (48), reliability (10), v1 (27), coordinator (4), Python adapter (12) and command (21 including the Python, Node and C fixtures, also run separately). Both reference workers, Python, command and HTTP each passed six [contract checks](../adapters.md#check-compatibility).
- `python3 -B -m unittest discover -s tests -p 'test_http*.py' -v` passed 21 on both Python versions. The [native commands](../../CONTRIBUTING.md#native-javascript-and-typescript) passed 40 replay, discovery and export checks and six shared checks each on Node v24.22.3 and v26.9.0.
- The five [fresh examples](../../evaluation/replay-examples/) matched the saved commit pairs, typed findings, test bytes and verification outcomes. 21 existing tests passed per side. Only the exported test failed on base for credit-split and on head for the other four. Stock-feed also verified base pass and head fail with only Git and cp on PATH and no PyYAML.
- [Common checks](../../AGENTS.md#checks-from-the-repository-root) ran 237 tests with zero skips and no unexpected failures. The historical configuration table and helper threshold checks remain expected failures. After clarifying the timeout help, reran the 21 HTTP checks and inspected help for all three configured checkouts. Public content passed on 410 files and `git diff --check` passed. The clean public export also passed all six HTTP contract checks.

**Completed locally on 2026-12-14.** Hosted Linux CI remains untested. Use services that adopt the inherited listener. The client restrictions cannot control project network access, detached children or effects outside disposable storage. Use only public fixtures and selected response values. [Session 11](11-developer-experience.md) is ready and has not started.
