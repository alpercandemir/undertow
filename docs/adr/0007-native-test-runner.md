# 0007 · Verify one standalone node:test file

Accepted on 2026-12-14. Implements [0005](0005-native-runtime-order.md) and [0006](0006-adapter-frames.md).

Use the built-in Node.js test runner on 24.x and 26.x. The runner version follows Node. No npm test framework or project configuration is needed. Keep TypeScript 5.9.3 pinned in the adapter lockfile. Export an ES module. For TypeScript, rebuild the target with the same compiler settings used in replay.

## Experiment

Ran `node --test --test-reporter=./report.mjs q.test.mjs` on v24.22.3 and v26.9.0 with the [query fixtures](../../examples/javascript-replay/), including the freshly transpiled TypeScript pair. The matching assertion passed with exit 0. A setup exception and a mismatch both exited 1. Only the mismatch identified the test, assertion stack frame, operator and typed actual and expected values. An additional failing `after` hook produced another failure. A failing `afterEach` could disappear behind the original assertion failure on both versions.

Filtering the generated test out with `--test-skip-pattern=.*` gave a successful file result without a named assertion. A late timer error gave a diagnostic with the same failure count as the assertion alone. A throwing process exit handler produced additional output after the file summary. The [verification controls](../../tests/test_javascript_adapter.py) check these failure modes alongside unrelated assertions, skipped tests and missing dependencies.

## Consequences

Require a single named test, the expected file, clean runner summaries and the matching exit. Inspect the assertion in the structured event stream. Keep target output separate. Reject project test-runner imports during the observed call because hooks could mask a second failure. Custom runners, loaders and project test setup are outside this format. Recheck event shapes before adding Node majors. See the [native guide](../javascript-replay.md).
