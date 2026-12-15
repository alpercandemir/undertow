# 0018 · Bind the decision preview to one current comparison

[Session 21](0019-selected-test-commit.md) implements one conditional
test commit after a fresh choice. This record retains its original scope.

Accepted on 2026-12-15 for [Session 20](../plans/20-review-decision.md).
Implements the choice in [ADR 0013](0013-test-adoption.md). Extends
[the plan index](0015-automatic-plans.md) and [publisher](0016-pr-feedback.md).
The PR review still verifies both test options. The manual job ends at its summary.

## Identity

A Python finding ID can recur on a new commit. Publish one copyable
`ut1.PR.RUN.ATTEMPT.ARTIFACT.ZIP_SHA256.FINDING_ID` for each displayed,
unique Python or native finding on a successful review. All numbers are
positive decimal IDs. Both digests are full lowercase hex. Keep the link
on the consumer's own workflow page. Input values are data. They cannot
choose a host, path, repository, workflow revision or branch.

The reference locates evidence. Establish its origin independently.

1. Require a fresh default-branch dispatch, current tip and matching actor
   login and ID. Check [current repository permission](https://docs.github.com/en/rest/collaborators/collaborators#get-repository-permissions-for-a-user)
   for write or admin. Recheck before reporting a choice. Skip ends without
   reading a finding. Refuse a rerun even if the actor still has access.
2. Match caller path, workflow ID, repository IDs, both immutable reusable
   workflow references and templates, including their engine pins. Require
   the caller blob on the PR head to match the trusted default-branch copy.
   Resolve one open internal PR. Compare the original run's own head and
   branch with the live PR. Check the latest successful attempt and reject
   superseding same-head reviews, including pending ones.
3. A step after upload records the attempt, artifact ID and digest from
   the upload action. Require both successful steps in the exact
   [attempt's comparison job](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt).
   Match artifact metadata and the bounded download to that record.
   This preserves the original upload identity even if someone submits
   a replacement ID and recomputes the checksum.
4. Check the live target, merge base, head, engine and every archived group.
   Each new result adds `binding_sha256`, the plan's ordered JSON digest of
   `[group, configuration_digest(config)]`. Compare it with the group and
   receipt's settings digest. Preserve nested input order and distinguish
   numbers from booleans. Require one confirmed finding across all reports.
   Older indexes remain readable for feedback but cannot support selection.

## Boundary

The wrong-ref job requests no permissions and performs no checkout.
GitHub reported only Metadata read in the [hosted check](../plans/20-review-decision.md#hosted-evidence).
The decision reader uses only
read grants and the pinned Undertow checkout. It never imports consumer
code or renders supplied Markdown. It rechecks freshness and shows one
bounded, timestamped summary. There is no reusable decision output, proof
of test verification, approval queue or write token. The review and the
advisory publisher retain their existing scopes.

These reads cannot be atomic. Later changes invalidate the snapshot. The
comparison runner and trusted internal workflow authors remain inside the
[trust boundary](../../SECURITY.md). A digest cannot attest to execution
on a compromised runner. A future writer must require a fresh choice.
