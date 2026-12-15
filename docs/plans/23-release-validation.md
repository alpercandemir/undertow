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

- [x] A reviewer completes the supported path without local installation, CLI, manual test download, third-party account or source edit by Undertow. Show one intentional change, one requested fix and one case left open.
- [x] Report coverage and adoption denominators against [roadmap criteria](../roadmap.md#pilot-running-alongside-engineering). Record unknowns and retain the stable hold for incomplete adoption or unresolved checks.
- [x] Publishable notes match tested behavior, version compatibility and rollback evidence. Record a decision and next condition. Finishing the assessment creates no tag, release, major alias or Marketplace listing.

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

### 2026-12-15 · Completed assessment

**Done.** [Assessment](../../evaluation/release-validation-2026-12-15.md) ·
[Hosted record](23-hosted-evidence.json) · [Local record](23-local-evidence.json) ·
[Notes](../release-notes.md#session-23-candidate) · [Rollback](../actions-migration.md#tested-transition)

The Session 22 archive failed the required caller-path check and omitted
the fork disclosure from generated notes. Integrated the 58 outstanding
paths from this checkout, migration guide and build script in a separate
full-history copy. After explicit approval pushed only
`d298be5e9549b038e4cb4d0c8fb1b543705b411d` to
`codex/release-candidate/session23`. Review `c6aecbf..d298be5`.
The new distribution passed both checks. [CI and rehearsal](https://github.com/alpercandemir/undertow/actions/runs/49537684083/attempts/1)
passed with no approval inputs. Publish skipped. Checked the ZIP,
manifest, all file hashes, both workflow pins and exact consumer bytes.

The separately approved private trial covered nine drafts. A reviewer
used the GitHub form for skip and both choices. Two verified single-file
additions, one rejected stale reference, four untouched approval waits
and independent CI runs are documented in the assessment. The author's
separate fix passed all three tests. The same comment retained a partial
coverage warning for the excluded test file. Clarified the quiet rule
locally against that result. The final README, example pins, PR guide,
notes, migration results, roadmap, plan, assessment and two evidence
records are checkout changes after the candidate. Private links and raw
records remain in ignored storage.

Local full suite 369, zero skips, two expected historical failures.
Hosted general CI 369 with the same two expected failures and 50 optional
Node skips. Both native jobs ran both placement checks. Five examples,
discovery, adapter, installed, Actions, reliability, archive, actionlint,
public content and whitespace checks passed.

Continue evaluation. No release, major alias, listing or package upload.
Independent setup time and adoption remain unknown. Preserve 0/2 external
projects, 0/10 external and 0/10 internal reviews. Reassess after prospective
enrollment and the original qualifying slots. Revalidate any changed build
before a separate publication decision. Real fork validation remains open
under [ADR 0017](../adr/0017-hosted-fork-validation.md). Stop after Session 23.
