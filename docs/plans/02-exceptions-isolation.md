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

- [ ] The type change exports a test that passes only on the selected side for each choice. Identical exception types compare unchanged.
- [ ] The marker case produces no false finding. A later real difference still appears. The existing in-memory state regression stays green.
- [ ] A repeated batch cannot read a previous batch's marker. Temporary files are cleaned after normal completion and forced timeout.
- [ ] Coverage from 01 reconciles with the updated classifications. The working branch and files are unchanged by replay.

Run the common checks and record the marker and two exception verification outcomes. Keep the one-finding default.

## Handoff

Add dated evidence here when work begins.
