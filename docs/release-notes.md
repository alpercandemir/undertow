# GitHub release plan

**Unpublished draft.** `v0.10.0-rc.1` is a proposed prerelease name.
The Python package is `0.10.0`. Neither the package version nor the proposed
name identifies a tested Actions build. Use its workflow commit, engine
commit and manifest digest. See [setup](pull-requests.md#set-up-once) and
[migration and rollback](actions-migration.md). The real fork exercise
remains unverified under [ADR 0017](adr/0017-hosted-fork-validation.md).

## What the first Actions release must demonstrate

A maintainer adds one caller file on the default branch. Reviewers open
trusted internal PRs, inspect coverage and decide whether to keep a test.
The only write to a PR branch is a verified test requested by an authorized
reviewer. A finding alone never causes a commit.

| Claim to verify before announcing it | Evidence |
| --- | --- |
| One-file setup and reviewed dependency preparation | [Consumer installation](plans/16-actions-distribution.md) and [clean environments](plans/17-project-setup.md) |
| Useful review without configuration | [Discovery controls and missed targets](plans/18-automatic-discovery.md) |
| A single PR comment and explicit choice | [PR states](plans/19-pr-feedback.md) and [form run](plans/20-review-decision.md) |
| Only the chosen test reaches the branch | [Test diff and both proofs](plans/21-test-commit.md) |
| Bounded operation and meaningful adoption | [Reliability report](plans/22-actions-reliability.md) and [release assessment](plans/23-release-validation.md) |

## Current dry run

The [maintainer workflow](../.github/workflows/release.yml) runs on pushes to
`codex/release-candidate/**` and supports manual dispatch once installed on
the default branch. Leave both approval fields empty. It calls CI at the
same commit, including installed checks on Node 24 and 26, then checks the
previous caller contract and lints the workflows. Only a successful run
can build and upload a candidate.

The [build](../scripts/build-candidate.sh) requires a clean checkout at the
event SHA. It generates a wheel, source archive, notes since the previous
version tag, and a standalone `undertow.yml` with both calls bound to that
SHA. The source example points to an already available revision because
a commit cannot contain its own ID. Verify the artifact digest and
`SHA256SUMS` separately. Use the manifest's SHA-256 to identify the build.
Compare the generated caller against the tested consumer before promotion.
[Session 16 evidence](plans/16-actions-distribution.md#hosted-evidence)
records the first rehearsal. [Session 19](plans/19-pr-feedback.md) adds the caller permission upgrade and isolated advisory publisher.
[Session 20](plans/20-review-decision.md#hosted-evidence) exercised the read-only
decision form on GitHub. The [candidate run](https://github.com/alpercandemir/undertow/actions/runs/49511216036/attempts/1)
passed CI and the dry run. The publish job skipped. [Session 21](plans/21-test-commit.md#handoff) changes the manual grant to
contents write and keeps project execution read-only. A fresh choice may
commit one test. Automatic review no longer exports tests. The [Session 21
candidate](https://github.com/alpercandemir/undertow/actions/runs/49525444785/attempts/1)
passed CI and the dry run with publication skipped. [Both hosted choices](plans/21-test-commit.md#hosted-acceptance)
added exactly one file. GitHub required approval for the resulting PR
workflows. The independent suite was dispatched separately. Release approval
remains pending.

The [Session 22 rehearsal](https://github.com/alpercandemir/undertow/actions/runs/49531370205/attempts/1)
passed CI and the dry run with publication skipped. See the
[reliability report](../evaluation/actions-reliability-2026-12-15.md) for
timing, cancellation, access and recovery evidence.

The separate `publish` job requires a default-branch dispatch with both the
reviewed SHA and matching manifest digest. It references the `release`
environment and has no token permissions or publication command. Configure
required reviewers on that environment before enabling any release operation.
The environment name alone does not enforce independent approval.

## Release workflow

1. Start a candidate from a reviewed commit in Undertow. Build the exact
   artifacts, run compatibility tests and call the reusable workflows by
   full SHA from an independent consumer. Exercise upgrades and rollback.
2. Generate notes from changes since the previous release. Include supported
   runtime and manifest combinations, permission changes, limitations,
   migration steps, checksums and links to reproducible hosted evidence.
3. Review the candidate as a prerelease. A maintainer approves the precise
   revision and artifacts before the release job can publish. Failed checks
   or a changed commit invalidate approval. Keep publication separate from
   the consumer jobs.
4. Use semantic versions. Keep published version tags fixed. Promote a
   compatible major alias only after stable approval. A full commit SHA
   remains the reproducible reference. Keep the [v1.0 hold](roadmap.md#readiness-decision)
   until reassessment. Evaluate Marketplace distribution separately.

## Migration after publication

Use the tested caller attached to the approved release. Replace the old
standalone review job and copied callee together. Check both event handlers,
permissions and release references. Keep the root scenario and probes for
additional cases. Inspect a trusted PR for duplicate comments and choose a test
on a disposable branch before broad rollout. To roll back, restore the previous
reviewed caller and grants together. Keep historical evidence bound to the
original revision pair.

## Post-release fork validation

- [ ] After merge, push and publication, verify fork exclusion on the
  released version. [ADR 0017](adr/0017-hosted-fork-validation.md) leaves
  this behavior unverified at release. Keep that limitation in the notes.

Use an authorized Showcase fork and a dedicated non-default target containing
only the released caller and a typed Python fee function. Open a draft with
only the change from `amount >= 100` to `amount > 100`. Inspect the full diff,
unchanged caller and distinct repository IDs. Keep existing guards and grants.

Record the release, pins, target, merge base, head, event, run URL, attempt,
timing, checks, jobs, available logs and observed grants in new evidence.
Confirm review skipped before checkout, publication and adoption stayed
inactive, and no workflow artifact, comment or commit appeared. Record the
GitHub conclusion separately from the skip reason. Leave the check open if
the event is suppressed, awaits approval or fails at startup.
