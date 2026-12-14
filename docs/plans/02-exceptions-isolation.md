# Session 02 · Exception changes and pristine snapshots

**Requires 01.** [Queue and status](../roadmap.md#implementation-queue) · [Checks](../../AGENTS.md#checks-from-the-repository-root) · [Handoff procedure](../sessions.md#handoff)

UT-003 and UT-004 · [Core decision](../adr/0001-language-independent-core.md) · [Verification behavior](../architecture.md) · [Session 01](01-case-coverage.md)

Ensure that an exception contract change can become a finding and that the same input can reproduce it without earlier filesystem writes. Trace `discover.compare`, `run_cases.invoke`, the active Git snapshot helper, `write_test.render` and `verify_test.py`.

## First failing examples

1. Update the mixed case from 01. Expect the second case to become a confirmed ValueError → TypeError finding. Try both expectation choices.
2. Use two named cases. Case A touches a marker in its snapshot and returns zero. Case B returns zero if the marker is absent, otherwise 1 on base and 2 on head. Running B alone must reject the apparent change. Today the reused directory lets it through until export verification.

## Work in order

1. Compare stable exception types on both sides. Keep message-only changes out of scope. Document how the Python adapter identifies types and test the equal-type control. Retain return-to-raise and raise-to-return comparisons.
2. Give independent repeat batches and single-case confirmations clean starting files on each side. Reuse immutable archive data if useful. Bound the work, clean up on timeout and avoid sharing writable state between targets.
3. Preserve the reason for a rejected candidate, then try a later independently reproducible change. Explain the boundary between resetting files and external side effects.
4. Verify the generated assertion against both fresh revisions. Handle setup or import failures as unavailable even when the probe also tests exceptions.

## Acceptance

- [x] The type change exports a test that passes only on the selected side for each choice. Identical exception types compare unchanged.
- [x] The marker case produces no false finding. A later real difference still appears. The existing in-memory state regression stays green.
- [x] A repeated batch cannot read a previous batch's marker. Temporary files are cleaned after normal completion and forced timeout.
- [x] Coverage from 01 reconciles with the updated classifications. The working branch and files are unchanged by replay.

Run the common checks and record the marker and two exception verification outcomes. Keep the one-finding default.

## Handoff

2026-12-14 · Started UT-003–004 at `e5d4f74` with the eight unstaged changes listed in the Session 01 handoff. Confirmed case dispositions, coverage, CLI output and tests in the checkout. Scope covers exception comparison and verification, fresh worker files and cleanup. The active snapshot helper is in `actions/test-replay/replay.py`.

2026-12-14 · Completed locally. The diff against `e5d4f74` includes Session 01. Session 02 changed `actions/behavior-replay/{discover,run_cases,review,write_test}.py`, `tests/test_behavior_replay.py`, `docs/{architecture,behavior-replay,roadmap}.md` and this plan.

- The mixed probe on `5c9785a` → `df2c361` first reported no difference and 1 of 2 comparable. Now both cases compare. The normal case is unchanged and `probe(-1)` confirms ValueError → TypeError. Inspected both generated tests, verification records and pytest logs. Choosing base gave base pass and head assertion failure. Choosing head gave base assertion failure and head pass. Message-only changes stayed unchanged. Setup and import failures prevented verification.
- On `1f4badb` → `cdf615a` the marker initially produced a false 1 → 2 finding. Now B is unconfirmed with the isolation reason, 1 of 2 comparable and no export. With C added, 3 → 4 was the only finding (2 of 3 comparable). The in-memory regression passed.
- Repeat batches, targets, probe copies and verification sides started clean. Scratch directories were empty after success and a forced eight-second worker timeout. Branch, HEAD, a local edit and an untracked file survived branch review.
- Python 3.12.13 and pytest 8.3.5 ran 34 focused tests successfully. The full suite ran 85 tests with the same two expected source-review failures as the 72-test baseline and no skips. All five examples matched their saved v1 fields and verified the intended side. Stock-feed retained numeric zero versus false and two unevaluated cases. Public content (319 files) and `git diff --check` passed.
- [Limits](../behavior-replay.md#exceptions-and-isolation) include same-name exception classes, intentional ImportError, external effects and file copying within the worker budget. The one-finding limit per target remains. [Session 03](03-findings-reports.md) is ready.
