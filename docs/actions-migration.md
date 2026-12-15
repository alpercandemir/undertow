# Upgrade and roll back the GitHub caller

Use a trusted disposable internal branch. Have a maintainer keep a copy of
the complete previous workflow files and the exact commit where they worked.
Preserve project CI, reviewed root scenarios, probes and any dependency policy.
The [earlier rollback](plans/16-actions-distribution.md#hosted-evidence)
covered the copied callee. A new build needs its own rehearsal.

## Identify the starting point

| Installed version | What to preserve |
| --- | --- |
| Standalone job or local reusable workflow | The event job, copied callee, all grants and any literal requirements input. |
| [Session 20](plans/20-review-decision.md#hosted-evidence) | Both calls at `17d7811dab5700572c585a149ead189273af16da`. The form previews a choice with read access. Automatic review can generate both test options. |
| [Session 22](plans/22-actions-reliability.md#handoff) | Both calls at `c6aecbfc8924cf95af2449de1502fc28dc7d3b76`. Automatic review creates no tests. A new decision can commit one. Restoring this version retains write access. |

## Replace the caller

1. Check the candidate's successful CI, standalone `undertow.yml` and
   manifest. Confirm both external calls use its full workflow SHA.
   The file at that path inside Undertow's own workflows is a legacy callee.
2. Replace the old trigger and any local callee in one reviewed change on
   the default branch. Keep one `.github/workflows/undertow.yml`. Check
   [requirements overrides](pull-requests.md#upgrade-or-roll-back) before
   changing dependency selection. Do not run two review jobs in parallel.
3. Check the three internal PR events (opened, reopened and synchronize)
   and one manual dispatch with `skip` as default. The review call grants
   contents and Actions read plus pull requests write. The manual call
   grants Actions and pull requests read plus contents write. Verify the
   [actual job grants](../SECURITY.md#planned-github-actions-permissions)
   in the run. Only the writer can change the branch.
4. Start a fresh PR branch with the same caller. Change a typed payment
   threshold from `>= 100` to `> 100`. Check for one comparison, two
   matching controls and one current advisory comment. Check the attempt,
   head and finding before [choosing](pull-requests.md#select-one-finding).
   Inspect the one-file commit and project CI separately.

## Restore the previous version

Restore the saved files and permissions together through normal review.
Compare the entire caller with the saved version, including both pins and
triggers. Start a fresh comparison on the restored pair. Check the comment,
artifact types and effective permissions against the original run. A previous
reference or a rerun cannot authorize a new commit. Inspect any pending or
uncertain writes before proceeding. Changing workflows leaves existing
test commits and past evidence intact.
