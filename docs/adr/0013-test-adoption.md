# 0013 · Verify and commit one explicitly selected test

[Session 21](0019-selected-test-commit.md) implements one conditional
test commit after a fresh choice. This record retains its original scope.

Accepted on 2026-12-15 for [Sessions 20](../plans/20-review-decision.md)
and [21](../plans/21-test-commit.md). Supersedes eager dual export and manual
adoption in [0011](0011-actions-review.md). Retains the proof requirements of
[0006](0006-adapter-frames.md), [0007](0007-native-test-runner.md),
[0009](0009-installed-review.md) and [0010](0010-ordered-input-identity.md).

## Choice

The automatic review ends with evidence. Include a copyable finding reference
and link to the same caller's [Run workflow form](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).
An authorized repository writer selects the default branch, supplies that reference
and chooses original (`base`) or changed (`head`). Use a safe initial choice
that cannot write. Explain the branch, input and consequences in the PR.
GitHub [choice inputs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onworkflow_dispatchinputs)
have declared options. Avoid assumptions about dynamic menus or prefilled links.

Treat the reference as a lookup key. Resolve exactly one repository, open
same-repository PR, successful evidence upload, trusted workflow revision,
run and attempt, target tip, merge base, exact head, ordered scenario,
full finding ID and observed pair. Check artifact origin, integrity and
freshness against GitHub metadata. Reject replaced or expired evidence and
ambiguous IDs. A checksum alone cannot establish provenance. An old Python
finding ID can recur across commits. A new head requires a new review and choice.

## Verification and write

1. Check the dispatch ref, actor's current permission and selected side.
   Never infer approval from a comment, label, successful CI or rerun.
2. In a fresh read-only job, reconstruct the exact plan and settings.
   Determine a supported, unused project test path. Generate only this test.
   Verify its exact bytes on both snapshots. Require a pass on the chosen
   revision and the intended assertion failure with the recorded observation
   on the other. Preserve type distinctions. A separate check must show the
   file works in its proposed location.
3. A fresh job with narrowly scoped write access validates the run, file,
   path, proofs and current PR state again. Never execute project code in
   this job. Add only that file to the existing PR branch using an atomic
   head condition such as [expectedHeadOid](https://docs.github.com/en/graphql/reference/commits#createcommitonbranchinput).
   Refuse a moved branch, the default branch, a disallowed write or an existing file.
   Serialize writes per PR and reconcile uncertain retries before writing.
4. Link the commit and proofs in Actions. The original pair remains historical.
   A test preserving base can fail on the PR until the author fixes the change.
   The reviewer can leave the question open instead. A verified test proves
   only this comparison. Report the project's own CI separately, including
   [approval or trigger limitations](https://docs.github.com/en/actions/concepts/security/github_token#when-github_token-triggers-workflow-runs).

## Consequences

Without a decision there is no test generation, verification or branch write. Command and HTTP
findings cannot request tests. The selected file must remain inspectable
in the resulting diff. Multiple findings require fresh decisions against
current evidence after each commit. If a fix removes a finding, retain the old
record for audit and refuse to apply it to the new head. Never fall back to
a direct push, a second PR, or an unverified draft.
