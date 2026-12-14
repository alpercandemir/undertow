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

- [x] The matrix covers all three replay statuses and distinguishes complete from partial coverage. An unrelated failure cannot produce a verified file.
- [x] The five controls verify the expected side. The full regression suite has no unexplained changes from the starting baseline.
- [x] A contributor can reproduce the matrix and understand status, coverage and evidence with the checked-in instructions.
- [x] Record remaining limitations, action checks and the reference commands Session 06 must preserve.

Run all common checks. Leave package moves and protocol changes to 05–06.

## Handoff

2026-12-14 · Started UT-007–008 at `e5d4f74` with 13 unstaged paths from Sessions 01–03 and untracked `tests/data/behavior-v2.json`. Verified v2 case accounting, isolated confirmation, bounded findings, selection by ID, two-sided verification and v1/v2 readers in the checkout. Scope covers the CLI and Action matrix, five controls and current documentation. The guides and roadmap already contain earlier session edits.

2026-12-14 · Completed locally. The diff from `e5d4f74` includes Sessions 01–03. Review the new [matrix](../../tests/test_replay_reliability.py), `actions/behavior-replay/{discover.py,review.py,action.yml}`, CI, README, CONTRIBUTING, the example README, local guide, architecture, manual workflow, roadmap and this plan. Earlier work including the untracked v2 fixture remains in place.

- On `155b66f` → `8475d42` the terminal initially omitted the status shown in Markdown. Both now identify an observed difference with 3/4 comparable. An unsupported return and unchanged null accompany numeric zero → false and ValueError → TypeError. Selecting stock for base verified pass/fail. Selecting the exception for head verified fail/pass. The record links the selected ID and both SHAs.
- The [CLI matrix](../../CONTRIBUTING.md#replay-reliability-matrix) checks all statuses, partial and complete coverage, a real worker timeout, skip and marker rejection. An unrelated pytest assertion gave exit 1, base pass, head unavailable, logs and no saved test.
- The local Action step initially exposed a finding after losing the summary. Either missing file now yields `unavailable`, a fallback summary and no upload path. Complete pairs retained the exact summary and artifact directory for all three statuses with step exit 0. No hosted run or upload. The manual workflow still pins a v1 producer.
- Python 3.12.13 and pytest 8.3.5 ran 48 focused tests, 10 matrix tests and 111 total. All 101 baseline outcomes matched, including two expected source-review failures and no skips. Public content (321 files) and `git diff --check` passed.
- Across [five controls](../../evaluation/replay-examples/README.md), 21 ordinary tests passed on each side. Only the generated assertion failed on the opposite side. Branch verification confirmed base for refunds, invoice-export, departure-board and stock-feed, head for credit-split. Commit pairs and observations matched saved v1 evidence and exported files matched byte for byte. Frozen inputs and results are unchanged.
- Session 06 should preserve the [tested reference commands](../../CONTRIBUTING.md#reference-commands-for-the-python-migration), named-case matrix and Action outputs. The default cap can leave inputs unevaluated. Cases share batch state and [external effects persist](../behavior-replay.md#exceptions-and-isolation). Verification covers one selected test. [Session 05](05-adapter-contract.md) is ready.
