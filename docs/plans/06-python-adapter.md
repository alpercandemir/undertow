# Session 06 · Extract the coordinator and Python adapter

**Requires 05.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

[Core](../adr/0001-language-independent-core.md) · [Protocol](../adr/0002-adapter-protocol.md) · [Monorepo](../adr/0004-monorepo.md) · [Contract handoff](05-adapter-contract.md)

Route the existing Python workflow through the contract from 05. Use the [current component map](../architecture.md) and the Session 04 matrix as migration controls. Inspect every reference to the action scripts, including evaluation workers and CI.

## First check

Characterize one named probe and one generated numeric probe through the current commands. Record input types, commit identities, findings, evidence IDs, selected-side results and unavailable diagnostics. Replay the same fixtures through the extracted coordinator and compare semantics, excluding temporary paths and timings.

## Work in order

1. Create importable modules under `src/undertow/` for the coordinator, Git, reports and Python adapter. Move one tested responsibility at a time. Keep old action entry points as thin wrappers and test isolated Python invocation from outside the repository.
2. Move AST filtering, Python annotations, module provenance, native value conversion and display, pytest generation and failure inspection into the adapter. Keep repeat and isolation policy, comparison, budgets, selection and the final save decision in the core.
3. Run Python through the 05 contract. Verify the adapter loads code from the intended revision. Use the basic fixture adapter to check the coordinator without Python-specific flags or pytest imports.
4. Check source packaging, workflow paths, worker digests in evaluation tooling and contributor instructions. Distinguish pinned historical code from live references. Update the component map.

## Acceptance

- [ ] The Python adapter passes contract tests. Existing branch review, exact-SHA discovery, saved-report export and Action invocation still work from a checkout.
- [ ] Session 04 controls and all five examples retain equivalent results. Any intentional differences are documented and covered.
- [ ] The coordinator can drive the basic fixture using adapter metadata. Its comparison logic has no Python AST, module import or pytest knowledge.
- [ ] A Python-only run requires no secondary runtime. Public entry points and CI can locate the package without a developer-specific path.

Run common and contract checks. Record final module locations and how to invoke the coordinator for 07. Leave new runtime support to later sessions.

## Handoff

Add dated evidence here when work begins.
