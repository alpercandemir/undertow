# Session 09 · Verified JavaScript and TypeScript tests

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

- [ ] A JavaScript return-value case and a TypeScript async case produce standalone tests that run without Undertow. Exercise both expectation choices and a rejection.
- [ ] The chosen side passes. The other fails at the intended assertion with the recorded observation. Negative controls, edited scenarios and ambiguous IDs produce no verified artifact.
- [ ] An unrelated failing test or stale build cannot satisfy verification. Existing destination contents survive a collision.
- [ ] The adapter passes the same verification contract as Python and reports unsupported runner configurations clearly.

Run common, protocol and native checks. Include the verification outcomes and runner command for each fixture in the handoff.

## Handoff

Add dated evidence here when work begins.
