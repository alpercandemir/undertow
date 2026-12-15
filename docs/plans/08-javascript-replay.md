# Session 08 · JavaScript and TypeScript replay

> **Transition note · 2026-12-15** — [Session 18](18-automatic-discovery.md) will use native discovery inside Actions. This session records the original suggestion interface.

**Requires 07.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Language order](../adr/0005-native-runtime-order.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Monorepo](../adr/0004-monorepo.md) · [Configuration](07-command-replay.md)

Validate native replay beyond Python. Begin with a small JavaScript library and a TypeScript project built from each snapshot. Reuse the contract fixtures and configuration from 05–07.

## First failing example

Create an async function that preserves a query when options are omitted. Only head clears it for empty options. Replay both inputs and a rejected promise. Require one reproducible difference, correct case identities and a distinct observation for application rejection.

## Work in order

1. Define supported Node.js versions, module formats and TypeScript build path. Pin dependencies and keep the adapter toolchain independent of Python-only runs. Document unsupported layouts and execution commands.
2. Implement the process contract for named cases, synchronous results, promises, thrown errors and rejected promises. Validate code provenance for source and built output. Keep application logging separate from the result channel.
3. Handle values outside the shared format explicitly. Include undefined, non-finite numbers, large integers and cyclic values. Avoid turning those values silently into null.
4. Add a narrow deterministic discovery path for supported changed exports. Generate an editable scenario suggestion, record its limitations and let the user supply missing inputs. Explain why unsupported targets were skipped.
5. Run the same case set against real JS and TS fixtures. Publish minimal examples, capability flags and the adapter contract command.

## Acceptance

- [x] JS and TS fixtures cover sync, async, rejection, unsupported output and a timeout. Both forms load the intended revision, including a test with stale build output.
- [x] The suggestion can be edited and executed. A change to an unsupported export cannot be reported as a clean comparison.
- [x] Application failure is distinguishable from worker failure. Contract, coverage and isolation checks pass without a new language switch in the core.
- [x] Replay and discovery are advertised accurately. Test generation remains unavailable until 09.

Run common, contract and native fixture checks. Record runtime versions, supported shapes and fixture paths for 09.

## Handoff

2026-12-14 · Started at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f` with 33 modified and 49 untracked files from 01–07. Saved the starting files and verified the coordinator, v1 client, configuration schema, command worker, three fixtures and prior handoff. Scope is native replay and discovery. Overlapping work includes configuration, CI, roadmap, architecture and adapter and contributor guides.

2026-12-14 · **Completed locally.** The diff from `e5d4f74` includes earlier sessions. Review the [checkout](../../actions/behavior-replay/javascript.py), [Node adapter](../../src/undertow/javascript/), [fixtures](../../examples/javascript-replay/), [guide](../javascript-replay.md), `tests/{javascript_contract,native_runtime,test_javascript_*}.py` and this plan. Of 82 starting paths, 70 stayed byte-identical. Reviewed overlapping edits in the shared schema, command configuration and CLI, CI, AGENTS, README, CONTRIBUTING, architecture, adapters, command guide, session instructions and roadmap. The coordinator, protocol files, Python adapter, historical evidence and frozen inputs stayed intact.

- The async query test first exited 2 with the checkout missing. The v1 test failed at worker startup. Both [example commands](../javascript-replay.md#try-both-projects) now compare all three cases. Only `empty` changes from `"?page=2"` to `""`. Omission preserves the query. Null produces `reject:TypeError`. The [shared runtime inputs](../../tests/test_javascript_adapter.py) also cover synchronous values, promises, throws, unsupported results and timeouts in [JavaScript](../../examples/javascript-replay/runtime.mjs) and [TypeScript](../../examples/javascript-replay/runtime.ts).
- The first TypeScript comparison incorrectly matched all cases by loading committed JavaScript. Rebuilding into an empty tree on each call exposes the changed helper. Broken head syntax stays unavailable. Explicit JS checks cover CommonJS and ESM, dirty files, symlinks, installed packages, missing lazy imports and cleanup after success, crash and timeout. The mixed report counts two comparable of three attempted across four planned cases, including a confirmed throw-to-rejection change.
- Discovery first rejected the flag. Editing and replaying the generated YAML reproduced the difference. A class initially appeared unchanged because both calls threw TypeError. Discovery now explains the unsupported export and explicit replay is unavailable. Changed variable exports and parameter mismatches receive individual diagnostics. Only `execute` and `discover` are advertised. See [supported projects](../javascript-replay.md#supported-projects) for the self-contained layouts and transpile-only TypeScript path.
- macOS 27.2.1 arm64, Git 2.54.0, Python 3.12.13, pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, Apple Clang 21.0.0, npm 11.19.1 and TypeScript 5.9.3. Ran the [native commands](../../CONTRIBUTING.md#native-javascript-and-typescript) on Node v24.22.3 and v26.9.0. Both passed 20 checks and all six contract tests. The documented npm install also worked from a clean public export. Explicit JavaScript replay passed there before installing the compiler.
- Ran the [common checks](../../AGENTS.md#checks-from-the-repository-root), [contract commands](../adapters.md#check-compatibility), [adapter and coordinator suites](../../CONTRIBUTING.md#adapter-contract), [command tests](../../CONTRIBUTING.md#command-replay) and [matrix](../../CONTRIBUTING.md#replay-reliability-matrix). Focused replay 48, protocol 27, coordinator 4, Python adapter 12, command 21 including three ecosystems and reliability 10 passed. Both reference workers, Python and command passed six contract tests apiece.
- Five fresh examples matched the stored commit pairs, typed findings, test source bytes and verification records. All 21 ordinary tests passed per side. Only the exported test failed opposite the choice, on base for credit-split and head for the other four. Stock-feed also verified base pass and head fail with only Git and cp on PATH and no PyYAML.
- Full discovery ran 196 tests with no skips or unexpected failures. The two expected historical source-review failures were the configuration table and helper threshold cases. Public content passed on 392 files and `git diff --check` passed. A separate check without Node returned unavailable with zero attempts and a runtime diagnostic.
- Hosted Linux CI remains untested. The new matrix covers both supported Node majors. Use trusted code. Detached processes, custom loaders and external effects remain outside isolation. [Session 09](09-native-export.md) is next. Start with the query fixtures and the verification controls from 04. No test runner was selected and no later work started.
