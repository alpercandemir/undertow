# Session 09 · Verified JavaScript and TypeScript tests

> **Transition note · 2026-12-15** — The two-sided proof rules remain in force. [Session 21](21-test-commit.md) adds an explicit decision and a controlled repository write.

**Requires 08.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Language order](../adr/0005-native-runtime-order.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Runtime fixtures](08-javascript-replay.md)

Extend the JS/TS adapter to full support with one native test runner. Start with a fixture from 08 and the Python verification controls from 04. Preserve the same standard for an expected failure across both runtimes.

## First failing example

Choose the old query behavior from 08. Make the other revision fail during setup before the generated assertion runs. Require the verifier to refuse the export even though the runner exits nonzero. Restore valid setup, then prove the generated assertion alone detects the recorded difference.

## Work in order

1. Evaluate a runner against JS and TS fixtures for deterministic invocation, test identity, setup and teardown reporting, assertion location and actual outcome. Record the choice and supported versions. Limit scope to one runner.
2. Generate a standalone test for the selected evidence ID and expectation. Preserve invocation, typed inputs, async behavior and thrown or rejected outcomes. Check probe or scenario identity and revision provenance.
3. Verify in fresh workspaces on both sides. Supply structured proof to the coordinator. Check that a different assertion, setup failure, skip, timeout or unexpected actual result prevents saving the final file.
4. Retain concise diagnostics and avoid overwriting existing tests. Document installation, execution and capability flags. Enable full support only for verified formats.

## Acceptance

- [x] A JavaScript return-value case and a TypeScript async case produce standalone tests that run without Undertow. Exercise both expectation choices and a rejection.
- [x] The chosen side passes. The other fails at the intended assertion with the recorded observation. Negative controls, edited scenarios and ambiguous IDs produce no verified artifact.
- [x] An unrelated failing test or stale build cannot satisfy verification. Existing destination contents survive a collision.
- [x] The adapter passes the same verification contract as Python and reports unsupported runner configurations clearly.

Run common, protocol and native checks. Include the verification outcomes and runner command for each fixture in the handoff.

## Handoff

2026-12-14 · Started at `e5d4f740039a72fdeee4c5b4673ad3dbc410f66f` with 34 modified and 73 untracked files from 01–08. Saved the starting files and checked the 08 handoff, adapter, shared coordinator, v1 client, configuration and both query fixtures. Scope is native test export. Overlap includes the native worker, checkout, tests, presentation, guides and roadmap.

2026-12-14 · **Local implementation and review.** The diff from `e5d4f74` includes Sessions 01–08. Compared against the saved start, 92 of the 107 existing changed files stayed byte-identical. Reviewed overlapping edits in the [native package](../../src/undertow/javascript/), command checkout presentation, optional [coordinator proof retention](../../src/undertow/coordinator.py), native tests and contract entry point, README, CONTRIBUTING, adapter, architecture and native guides and roadmap. New files include [ADR 0007](../adr/0007-native-test-runner.md), [exporter](../../src/undertow/javascript/export.py), [reporter](../../src/undertow/javascript/reporter.mjs) and [checkout tests](../../tests/test_javascript_export.py). Protocol and configuration schemas, Python adapter, frozen inputs and historical evidence stayed intact.

The first query check exited 2 because the checkout lacked `--expect`. With base selected and head setup broken, the runner exited 1 on head and the checkout refused the export. Restoring setup initially still gave unavailable. Checking the generated test and assertion frame, operator, expected and actual values and runner summaries made that positive test pass. The TypeScript test initially failed on both sides until verification used fresh emits. Edited findings, late errors, a masked afterEach failure and an in-snapshot draft edit each exposed a separate missing check.

### Runner evidence

Used the [native commands](../../CONTRIBUTING.md#native-javascript-and-typescript) on macOS 27.2.1 arm64 with Git 2.54.0, Apple Clang 21.0.0, Python 3.12.13, pytest 8.3.5, jsonschema 4.25.1, PyYAML 6.0.3, npm 11.19.1 and locked TypeScript 5.9.3. The documented relative-prefix npm install worked in a clean public export. Used built-in node:test on Node v24.22.3 and v26.9.0. Each verification invoked `node --test --test-reporter=<reporter.mjs file URL> --test-reporter-destination=<temporary events file> regression.test.mjs`. The independent command was `node --test regression.test.mjs` at the source or clean emit root. The [guide](../javascript-replay.md#run-the-saved-test-independently) includes the compiler flags.

| Fixture and choice on both Node versions | Base | Head | Saved |
| --- | --- | --- | --- |
| JavaScript query, base, broken head setup | Pass | Unavailable, exit 1 before assertion | No |
| JavaScript query, base, restored setup | Pass | Assertion observed `""` | Yes |
| TypeScript async query, head, stale JS present | Assertion observed `"?page=2"` | Pass | Yes |
| CommonJS nested return, head, explicit later ID | Assertion observed numeric 0 in `count` | Pass with boolean false | Yes |
| CommonJS error mode, base, first ID | Pass with `throw:RangeError` | Assertion observed `reject:RangeError` | Yes |
| Async return to rejection, head | Assertion observed null | Pass with `reject:TypeError` | Yes |
| Shared v1 stock, base then head | Pass then assertion observed 0 | Assertion observed false then pass | Protocol proofs only |

The [v1 controls](../../tests/test_javascript_adapter.py) and checkout suite also reject missing dependencies, unrelated assertions and tests, skips, timeouts, failed compilation, changed identities and ambiguous selection. The output collision preserved existing bytes. Draft-only export wrote no verification record and matched the subsequent verified bytes. Observing false in place of recorded zero prevented saving. On both Node versions, manually filtering out the assertion with `--test-skip-pattern=.*` produced a file pass and exit 0. The adapter refused the missing test. Ran both [documented query examples](../javascript-replay.md#keep-one-behavior) independently on Node 26 with base chosen. Both passed on base and failed at the generated assertion on head. Both proof digests matched each saved file.

### Regression checks

- [Common checks](../../AGENTS.md#checks-from-the-repository-root) and [adapter checks](../adapters.md#check-compatibility) passed for focused replay (48), reliability (10), protocol (27), coordinator (4), Python adapter (12) and command (21 including the three fixtures, also run separately). Both reference workers, Python and command passed six shared tests each.
- Five fresh examples matched stored commit pairs, typed findings, test bytes and verification results. All 21 ordinary tests passed per side. Only the exported test failed on base for credit-split and on head for the other four. Stock-feed also verified base pass and head fail with only Git and cp on PATH and no PyYAML.
- Both supported Node versions passed all 40 native checks and six shared contract tests each without skips. Explicit JavaScript export also worked in a clean public export without the compiler, with head passing and base failing at the recorded query.
- Full discovery ran 216 tests with no skips or unexpected failures. The historical configuration table and helper threshold cases remain expected failures. Public content passed on 396 files and `git diff --check` passed.

**Completed locally on 2026-12-14.** Hosted Linux CI remains untested. Use trusted code and ordinary module resolution. The runner checks do not sandbox external effects. [Session 10](10-http-replay.md) is ready and has not started.
