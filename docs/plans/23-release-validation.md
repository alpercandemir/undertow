# Session 23 · Show the complete review and decide release readiness

Requires 22. [Queue](../roadmap.md#implementation-queue) · [Actions design](../adr/0012-actions-lifecycle.md) · [Test adoption](../adr/0013-test-adoption.md) · [Checks](../sessions.md#actions-sessions)

Validate the complete experience from a clean consumer repository. Keep [the prior assessment](12-stabilization.md), [external pilot](../../evaluation/maintainer-replay-pilot.md) and [internal pilot](../../evaluation/pytest-export-pilot.md) reproducible and separate.

## First failing example

Follow the proposed quickstart on a new repository using only GitHub. The historical showcase demonstrates comparison and local adoption. It cannot prove a config-free installation, on-demand verification, guarded test commit or the final project CI result.

## Work in order

1. Pin the reviewed candidate in a new showcase. Run the payment change without configuration, add a reviewed overlapping case, select an expectation and inspect the single-file commit and both proofs. Include JS/TS, command and HTTP controls and a failed comparison.
2. Record exact caller and engine revisions, dependency locks, platform matrix, timing, clicks, approvals, test outcomes and any manual intervention. Repeat upgrade and rollback. Review all user-facing claims against hosted evidence and archive the migration instructions.
3. Keep the original ten prospective pilot slots and eligibility rules. Measure Actions usage separately. Automatic reruns cannot establish voluntary reuse. Report unavailable and missed slots, linked decisions, setup, maintenance and review minutes. Never backfill frozen pilot data.
4. Run [release automation](../release-notes.md) in dry run mode. Generate notes, checksums and migration guidance. Decide separately whether to propose a prerelease, continue evaluation or delay. Require explicit maintainer approval of the exact candidate for publication.

## Acceptance

- [ ] A reviewer completes the supported path without local installation, CLI, manual test download, third-party account or source edit by Undertow. Show one intentional change, one requested fix and one case left open.
- [ ] Report coverage and adoption denominators against [roadmap criteria](../roadmap.md#pilot-running-alongside-engineering). Record unknowns and retain the stable hold for incomplete adoption or unresolved checks.
- [ ] Publishable notes match tested behavior, version compatibility and rollback evidence. Record a decision and next condition. Finishing the assessment creates no tag, release, major alias or Marketplace listing.

## Hosted check

Link the exact showcase PR, runs, updated comment, decision, generated test diff, CI disposition, release rehearsal and rollback. Use synthetic examples. Store any private pilot records in the participating project and expose only permitted aggregate evidence.

Disclose the unverified [post-release fork check](../release-notes.md#post-release-fork-validation)
in the assessment and notes. [ADR 0017](../adr/0017-hosted-fork-validation.md)
excludes only that exercise from the pre-release requirements.

## Handoff

### 2026-12-15 · Starting state

Started on main at `6400abe6f4e2e01fc502bfccb84cbcdfb1c66f4d` with a clean
index, 43 modified and 69 untracked files. Existing changes include the
workflows, engine, tests, guides, queue, evidence and this plan. Recovered
`c6aecbfc8924cf95af2449de1502fc28dc7d3b76` from the verified full-history
bundle in a separate checkout. Verified its parent, remote tip, eight engine
pins, all 112 workflow, script, source and test files and the reliability
matrix. The generated caller matches the working example. The candidate
source archive still directs reviewers to local export.

Scope covers the distributed quickstart, GitHub reviewer journey, migration,
release rehearsal and separate adoption assessment. Preserve historical
records, pending approvals, frozen inputs, main and its index. No inherited
authorization for hosted work, enrollment or release.
