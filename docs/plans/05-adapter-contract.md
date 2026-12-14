# Session 05 · Domain model and adapter contract

**Requires 04.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

UT-009 and UT-010 · [Glossary](../../GLOSSARY.md) · [Core](../adr/0001-language-independent-core.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Monorepo](../adr/0004-monorepo.md)

Define the smallest public boundary that can describe the comparisons from 04 without assuming Python. Inspect the request and result files between `discover.observe` and `run_cases.py`, the persisted report schema and how `review.verify` checks a test.

## First failing example

Send two named cases through a tiny out-of-process fixture adapter. Return a numeric zero for one and a boolean false for the other. Verify that type and case identity survive the round trip. Return a result attributed to the wrong revision and require a diagnostic instead of a comparison.

## Work in order

1. Model revision, scenario, case, observation, comparison, finding, expectation and verification using the glossary. Map the current report to these concepts. Keep live process state and native types outside persisted core values.
2. Specify protocol v1 with machine-checkable message schemas, examples and transport rules. Cover capabilities, execution, optional discovery, generation and verification. Include request correlation, revision provenance, typed outcomes, unavailable reasons, size limits, deadlines and diagnostic channels.
3. Implement the minimum coordinator-side validation and reusable contract tests. Exercise a basic execution-only adapter and a fixture advertising optional operations. Reject unsupported operations explicitly. Keep application stdout separate from protocol frames.
4. Write an adapter author guide with a runnable fixture, compatibility policy and instructions for running the same checks against another adapter. Record material wire-format choices.

## Acceptance

- [ ] Valid request and response fixtures validate. Unknown protocol versions, malformed results, missing or duplicate cases, wrong revisions and crashes cannot create findings.
- [ ] Unsupported values are explained. Null, zero, false and a missing result stay distinct. Evidence can represent exception types and command exit status independently of harness failures.
- [ ] A basic adapter requires no test generator. The protocol and report can evolve independently.
- [ ] The new contract tests run in the repository test workflow and the 04 controls still pass.

Run the common checks plus the new contract suite. Record its command for 06–10. Keep the current Python workflow operational during this step.

## Handoff

Add dated evidence here when work begins.
