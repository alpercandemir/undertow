# Session 04 · Reliability checks and documentation

**Requires 03.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

UT-007 and UT-008 · [Core decision](../adr/0001-language-independent-core.md) · [Local guide](../behavior-replay.md) · [Architecture](../architecture.md) · [CI](../../.github/workflows/ci.yml)

Close the v0.6 milestone with an executable comparison matrix before extracting the engine. Read the evidence in plans 01–03. Keep this session focused on gaps across entry points.

## First check

Drive the branch review CLI against a disposable repository with an unsupported case, two confirmed changes and an unchanged control. Compare the console output, JSON, Markdown, selected test and verification record. Add the first missing end-to-end assertion, repair any discrepancy and repeat.

## Work in order

1. Cover clean, partial, unavailable, timeout, skipped export, both expectation choices, rejected state-dependent differences and unrelated pytest failures. Check exit codes and file presence as well as report text.
2. Confirm that the Action exposes the replay status even if the job itself succeeds. Check summary and artifact paths against a complete and an incomplete report pair. Distinguish local checks from any hosted run.
3. Run all five local examples. Cross-check the ordinary suites and exported assertion on each revision. Keep frozen evaluation inputs intact.
4. Update current guides, diagrams, contributor checks and examples to describe the behavior that now ships. Document comparison semantics, residual isolation limits, report migration and the scope of verification. Record durable trade-offs in an ADR if needed.

## Acceptance

- [ ] The matrix covers all three replay statuses and distinguishes complete from partial coverage. An unrelated failure cannot produce a verified file.
- [ ] The five controls verify the expected side. The full regression suite has no unexplained changes from the starting baseline.
- [ ] A contributor can reproduce the matrix and understand status, coverage and evidence with the checked-in instructions.
- [ ] Record remaining limitations, action checks and the reference commands Session 06 must preserve.

Run all common checks. Leave package moves and protocol changes to 05–06.

## Handoff

Add dated evidence here when work begins.
